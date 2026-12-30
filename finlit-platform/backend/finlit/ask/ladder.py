"""Task #771 (FinLit AI plan B7, the owner 18 Dec 2026: "I don't want any kind of ways that our model fails or our model didn't work, our model
didn't answer"): no question asked of FinLit AI ends in an error, a blank or "could not answer".

The fallback ladder (docs/ASK-AI.md "Never a dead end"). Each rung is tried only when the one above gave nothing the member can use:

  1. engine     the engine the Console's switch chose (ask/engine.py)
  2. standin    the next engine of the fallback order: after a provider error, a refusal with no text, an empty answer, a reply that is only a
                working note, a plan or a timeout message (task #866, ask/notes.py), or a failure after the
                first words (the half answer is cleared and the stand-in writes it whole; never a half answer with an error under it). With no
                stand-in, a passing fault (busy, connection, timeout, 5xx) is retried once on the same engine after a short pause ("retry").
  3. data       an answer without a model, from FinLit's own data: the B3 answer cards when they are in (`card_hook`), else our own writer's
                kept answer to this very question once its 14-day gate is open (rung "own", task #814 part 2), else the figures this
                answer already read (the company cards, the Learn pieces), each with its source and date, else a few quick reads made now
                (the companies the question names, FinLit Learn's pieces on its words); never an outside API
  4. have       "what FinLit has on this": says what is missing and why, and the FinLit pages that hold the nearest figures
  5. none       a real dead end (the scorecard's target is 0; only when even rung 4 could not be put together)

Every failure and every rung used is counted, a day at a time (Redis `ask:failed:<day>`, India time, kept 120 days; reasons and rungs only,
never a member's words or id), shown as the "Unanswered" row of the scorecard (ask/scorecard.py). A refused API key raises an alert in the
team's bell (jobs/alerts.Notifier, at most once per 6 hours per engine). Describe, never advise: every line of a no-model answer is checked
with the same advice check as a written answer, and the figures are FinLit's own, never worked out or invented.
"""
from __future__ import annotations

import asyncio
import contextvars
import functools
from .sentsplit import drop_brackets, sentences
import html
import json
import logging
import os
import re
import time
import datetime as _dt
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from .faqlead import CLOSEST_QUESTION, answer_line, straight as _faqlead_straight     # the one FAQ framing rule (WRITER, #2836)

log = logging.getLogger("finlit.ask.ladder")

FAILED_KEY = "ask:failed:{day}"
KEEP_DAYS = 120
RUNGS = ("standin", "retry", "own", "data", "have", "none")   # "own": task #814 part 2, our own writer's kept answer (after its 14-day gate)
# Why an answer did not come from the first engine as asked. Each is a field of ask:failed:<day> ("reason:<code>").
REASONS = {
    "busy": "the provider was busy (rate limit)",
    "key_refused": "the provider refused the API key",
    "unreachable": "the provider could not be reached or timed out",
    "refused_request": "the provider refused the request (400)",
    "provider_status": "the provider answered with an error status",
    "failed": "an error inside FinLit while putting the answer together",
    "declined": "the model declined with no text",
    "slow": "time ran out before any word",
    "ran_out": "time ran out; FinLit AI said what it had read",
    "empty": "the model wrote nothing",
    "working_note": "the reply was only a working note, a plan or a timeout message",
    "unfit": "the summary was not a short stance twice",
    "after_words": "the engine failed after its first words",
    "no_key": "no engine has an API key",
    "local_mode": "outside AI is switched off for this feature (local mode)",
    "budget": "every engine with a key reached its daily budget (Console > FinLit AI > Engine)",
    "own_data": "the question is about the member's own lists or account, answered on FinLit's own server (account data stays home)",
    "no_budget": "no daily budget is set for an engine with a key: set a daily budget first (Console > FinLit AI > Engine)",
    "no_price": "no price is known for the engine's model, so its cost cannot be capped: no outside answer starts (choose a model in the list)",
    "spend_unknown": "today's spend could not be read, so no outside answer starts (the daily cap fails closed)",
    "withdrawn": "the answer read like advice and was withdrawn",
    "withheld": "a Global Desk answer failed the desk's wording check",
    "allowance_used": "the month's questions were used up",
    "free_plan": "the plan has no written answers",
    "redis_down": "Redis did not answer (the per-minute limit let the question through)",
    "db_down": "Postgres did not answer (the allowance is settled later)",
}
FALLBACK_SECONDS = 12.0          # the whole no-model rung (its quick reads included) finishes within this
RETRY_PAUSE = 1.5                # the pause before the same engine is asked once more (a passing fault, no stand-in)
ALERT_EVERY = 6 * 3600           # a refused key raises the alert at most this often per engine (the Notifier also de-duplicates)
# companies read for a no-model answer when nothing was read yet: every one the question names, up to 5 (the Learn pieces route's own most);
# 2 read only two of the three cement makers M6-04 asks about (A12b's #873 analysis). The reads run together, each a small page read, within
# the answer's time left; one not done in time is left out.
CARD_READS = 5
PIECES = 3                       # FinLit Learn pieces in a no-model answer
SECTION_LINES = 5                # FinLit Learn section leads in a no-model answer, from the industry docs the question names (OWN-AI, #873 M6)
SECTION_DOCS = 4                 # Learn docs read for their section leads: the sub-industries named, the industry, its sub-industries (3 at most)
TEXT_WORDS = 70                  # words of one Learn piece shown
DATA_INTRO = "FinLit AI could not write a full answer just now, so here is what FinLit's own data shows on this, each with its source:"
DATA_INTRO_NO_MODEL = "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):"
HAVE_INTRO = "FinLit doesn't hold an answer to this question"   # the coordinator, 27 Dec 2026 (12:22): never "does not hold a figure that answers this directly"
HAVE_SUBJECT = "FinLit doesn't hold {subject}."                 # with the subject read
HAVE_LEAD = "FinLit doesn't hold"                              # how both begin
HAVE_INTRO_OLD = "FinLit does not hold a figure that answers this directly"   # stored conversations hold it: still read as an honest gap (ontopic)
ALLOWANCE_NOTE = ("You have used all {cap} FinLit AI questions of your plan this month; they renew on {renews}. This answer comes from FinLit's own "
                  "data, without a written answer, and did not use a question.")
FREE_NOTE = ("Written answers from FinLit AI are part of the paid plans; this answer comes from FinLit's own data, without a written answer. The "
             "listed questions answer at once on every plan.")
FACTS_AFTER_WITHDRAWN = "The figures FinLit read for this question, to judge for yourself:"

# The B3 answer cards (docs/finlit-ai/PLAN.md B3, built in parallel): `card_hook` is set by that module when it is in, as
# async (gw, question, symbol, reads) -> {"text", "tools"?, "calls"?, "pages"?} or None. Until then the minimal answer below is used.
CardHook = Callable[..., Awaitable[Optional[Dict[str, Any]]]]
card_hook: Optional[CardHook] = None


def _today(tz) -> str:
    return datetime.now(tz).date().isoformat()


def reason_of(exc: BaseException) -> str:
    """The reason code of a provider or internal error. Named by class name, so the SDKs need not be loaded to tell them apart."""
    if getattr(exc, "reason_code", None) in REASONS:          # engine.Capped: the daily cap's own reason
        return str(exc.reason_code)                            # type: ignore[attr-defined]
    names = {c.__name__ for c in type(exc).__mro__}
    if "RateLimitError" in names:
        return "busy"
    if "AuthenticationError" in names or "PermissionDeniedError" in names:
        return "key_refused"
    if names & {"APIConnectionError", "APITimeoutError", "TimeoutError", "ConnectError", "ReadTimeout"}:
        return "unreachable"
    if "BadRequestError" in names:
        return "refused_request"
    if "APIStatusError" in names or "InternalServerError" in names:
        return "provider_status"
    return "failed"


TRANSIENT = ("busy", "unreachable", "provider_status")


async def count(redis: Any, reason: str, rung: str, tz: Any = None, checking: bool = False) -> None:
    """One failure (its reason) and the rung that answered instead, in today's ask:failed:<day> (India time). Test questions and the drill are
    not counted here (the drill keeps its own record). Never breaks an answer."""
    if checking or redis is None:
        return
    try:
        from .service import IST
        k = FAILED_KEY.format(day=_today(tz or IST))
        async with redis.pipeline(transaction=False) as p:
            p.hincrby(k, "total", 1)
            p.hincrby(k, f"reason:{reason if reason in REASONS else 'failed'}", 1)
            p.hincrby(k, f"rung:{rung if rung in RUNGS else 'none'}", 1)
            p.expire(k, KEEP_DAYS * 86400)
            await p.execute()
    except Exception:   # nosec B110 - a counter must never break an answer
        pass


async def count_cut(redis: Any, n: int, tz: Any = None, checking: bool = False) -> None:
    """Task #866: `n` planning or working-note sentences cut from an answer that was otherwise whole, in today's ask:failed:<day> as
    "notes_cut" (not a failure: the total is not raised). Never breaks an answer."""
    if checking or redis is None or n <= 0:
        return
    try:
        from .service import IST
        k = FAILED_KEY.format(day=_today(tz or IST))
        async with redis.pipeline(transaction=False) as p:
            p.hincrby(k, "notes_cut", int(n))
            p.hincrby(k, "notes_cut_answers", 1)
            p.expire(k, KEEP_DAYS * 86400)
            await p.execute()
    except Exception:   # nosec B110 - a counter must never break an answer
        pass


async def totals(redis: Any, days: Sequence[str]) -> Tuple[Dict[str, int], int]:
    """The failure counts of these days added up, and how many of the days had a record."""
    out: Dict[str, int] = {}
    seen = 0
    for d in days:
        h = await redis.hgetall(FAILED_KEY.format(day=d))
        if not h:
            continue
        seen += 1
        for k, v in h.items():
            k = k.decode() if isinstance(k, bytes) else str(k)
            out[k] = out.get(k, 0) + int(v)
    return out, seen


async def alert_key_refused(store: Any, engine: str) -> None:
    """A refused API key is a real alert in the team's bell (jobs/alerts.Notifier: every administrator, linking to /console), at most once every
    6 hours per engine (a Redis mark; without Redis the Notifier's own de-duplication still holds). Never raises; run in the background."""
    name = {"openai": "OpenAI", "perplexity": "Perplexity"}.get(engine, "Anthropic")
    try:
        redis = getattr(store, "redis", None)
        if redis is not None:
            try:
                if not await redis.set(f"ask:alert:key:{engine}", "1", ex=ALERT_EVERY, nx=True):
                    return
            except Exception:   # nosec B110 - Redis down: the Notifier below still de-duplicates by its own table
                pass
        from ..jobs.alerts import Notifier
        await Notifier(store.pool, None, redis).alert(
            f"ask:key_refused:{engine}", f"FinLit AI: the {name} API key was refused",
            f"The {name} API refused FinLit's key just now (authentication). FinLit AI answered from another engine or from FinLit's own data "
            f"meanwhile. Check {name.upper() if engine != 'claude' else 'ANTHROPIC'}_API_KEY in /opt/finlit/.env.aws and the provider's dashboard "
            "(credit, key revoked).")
    except Exception:
        log.warning("ask: the refused-key alert could not be raised", exc_info=True)


# ---------------------------------------------------------------------------------------------------- the no-model answer
def _num(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and v not in (float("inf"), float("-inf")) else None


def _fmt(v: float) -> str:
    return f"{v:,.2f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{v:,.0f}"


def _env(text: Any) -> Optional[Dict[str, Any]]:
    """A tool result's envelope (ask/tools.run: {"tool", "data", "source", "asOf", ...}), or None."""
    if isinstance(text, list):          # a tool_result content given as blocks
        text = "".join(b.get("text", "") if isinstance(b, dict) else str(getattr(b, "text", "")) for b in text)
    if not isinstance(text, str) or not text.startswith("{"):
        return None
    try:
        env = json.loads(text)
    except ValueError:
        return None
    return env if isinstance(env, dict) else None


def _day(x: Any) -> Optional[str]:
    s = str(x or "")[:10]
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else None


def card_lines(data: Dict[str, Any], as_of: Any = None) -> List[str]:
    """A company card (get_company_card's data) as plain lines, every figure FinLit's own with its period. Pure: tested."""
    sym = str(data.get("symbol") or "").upper()
    prof = data.get("profile") if isinstance(data.get("profile"), dict) else {}
    tax = data.get("classification") if isinstance(data.get("classification"), dict) else {}
    name = prof.get("name") or prof.get("companyName") or sym
    where = " · ".join(str(x) for x in (tax.get("sector") or prof.get("sector"), tax.get("industry") or prof.get("industry")) if x)
    out = [f"**{name}** ({sym})" + (f", {where}" if where else "")]
    q = data.get("quote") if isinstance(data.get("quote"), dict) else {}
    price = _num(q.get("price"))
    if price:
        chg = _num(q.get("changePct") if q.get("changePct") is not None else q.get("pChange"))
        day = _day(q.get("asOf"))
        out.append(f"- Price: ₹{_fmt(price)}" + (f" ({chg:+.2f}% on the day)" if chg is not None else "") + (f", as of {day}" if day else ""))
    r52 = data.get("range52") if isinstance(data.get("range52"), dict) else {}
    hi, lo = _num(r52.get("high")), _num(r52.get("low"))
    if hi and lo:
        out.append(f"- 52-week range: ₹{_fmt(lo)} to ₹{_fmt(hi)}")
    metrics = [m for m in (data.get("keyMetrics") or []) if isinstance(m, dict) and _num(m.get("value")) is not None][:8]
    if metrics:
        parts = []
        for m in metrics:
            unit = str(m.get("unit") or "")
            v = _fmt(_num(m["value"]) or 0.0)
            val = f"{v}%" if unit == "%" else f"₹{v} Cr" if unit in ("Cr", "₹ Cr", "crore") else f"{v}{(' ' + unit) if unit and unit not in ('x',) else ('x' if unit == 'x' else '')}"
            parts.append(f"{m.get('label') or m.get('key')} {val}" + (f" ({m['period']})" if m.get("period") else ""))
        out.append("- Key figures: " + "; ".join(parts))
    rets = [r for r in (data.get("returns") or []) if isinstance(r, dict) and _num(r.get("price")) is not None][:5]
    if rets:
        out.append("- Price returns: " + "; ".join(f"{r.get('period')} {_num(r['price']):+.1f}%" for r in rets))
    prism = data.get("finlitPrism") if isinstance(data.get("finlitPrism"), dict) else {}
    score = _num(prism.get("score") if prism.get("score") is not None else prism.get("final"))
    if score is not None and prism.get("label"):
        out.append(f"- FinLit Prism: {_fmt(score)} of 100 ({prism['label']})")
    # every line with a figure names its source beside it, as a Learn line does (A12b's #873 analysis, 22 Dec 2026: a source on the
    # closing line only left each figure above it unsourced to a reader or grader)
    cite = f" (FinLit's {sym} company page, finlitventures.com/stocks/{sym})"
    out = out[:1] + [x + cite for x in out[1:]]
    day = _day(as_of)
    out.append(f"Source: FinLit's {sym} company page (finlitventures.com/stocks/{sym})" + (f", as of {day}" if day else "") + ".")
    return out if len(out) > 2 else []


_WORD = re.compile(r"[a-z][a-z0-9&-]{3,}")
_COMMON = {"what", "which", "when", "where", "does", "about", "with", "from", "that", "this", "have", "will", "there", "their", "much", "many",
           "company", "companies", "india", "indian", "today", "latest", "outlook", "explain", "tell"}


def on_topic(pieces: Sequence[Dict[str, Any]], question: str) -> List[Dict[str, Any]]:
    """The pieces in order of how many of the question's own words their document and heading carry (the search's order kept among equals);
    a piece whose title shares none of them goes last. Pure: tested."""
    words = {w for w in _WORD.findall((question or "").lower()) if w not in _COMMON}

    def hits(p: Dict[str, Any]) -> int:
        title = f"{p.get('doc') or ''} {p.get('heading') or ''} {p.get('cite') or ''}".lower()
        return sum(1 for w in words if w in title)
    return sorted([p for p in pieces if isinstance(p, dict)], key=lambda p: -hits(p))


def shown_pages(links: Sequence[Dict[str, str]], lines: Sequence[str]) -> List[Dict[str, str]]:
    """The "Read on FinLit" links without a Learn page the answer shows no line from (the owner's member run M9 Q6, 25 Dec 2026: "Why have
    Indian IT stocks moved ...?" was answered from the IT - Software doc and linked to Footwear, the open search's top piece, never shown). A
    Learn link stays when its page (address without view or anchor) is cited in a shown line. Other pages are kept as they are. Pure: tested."""
    shown = " ".join(str(x) for x in lines or [])
    def base(to: str) -> str:
        return re.split(r"[?#]", to or "", maxsplit=1)[0].rstrip("/")
    def cited(to: str) -> bool:             # the whole address: what follows it ends it (a page whose address only begins the same is not cited)
        return bool(re.search(re.escape(f"finlitventures.com{base(to)}") + r"""(?:$|[\s"')\]?#,;]|/(?:$|[\s"')\]?#,;]))""", shown))
    return [x for x in links if not str(x.get("to") or "").startswith("/learn/") or cited(str(x["to"]))]


# OWN-AI (the coordinator's C2, 27 Dec 2026; B7's go-ahead the same day): the word gate missed pages that answer in other words. "What was
# India's GDP growth last quarter, and what drove it?" (ECO-01) never counted GDP (under four letters), and its answering FAQ ("How fast did
# India grow in Jul-Sep 2026?") carries neither "growth" nor "quarter". So: an acronym the question writes in capitals (GDP, LRS, FTA) is one
# of its words, matched whole (each counts as a hit, but all count as one word towards the half needed, so a comparison of four schemes
# is not held to all four); and a closed list of word families reads "growth" in "grow", "drove" in "drivers" and "quarter" in a quarter
# written as months (never a general cut: "month" is not "mon"). Words saying when stay counted: Fed and IMF pages answer "next year" in
# those words, and leaving them out let sector pages through on one word (the 623, 27 Dec 2026).
_GATE_FAMILY = {"growth": r"grow", "grew": r"grow", "growing": r"grow", "grows": r"grow", "grown": r"grow",
                "drove": r"driv", "drives": r"driv", "driven": r"driv", "driving": r"driv", "drivers": r"driv", "driver": r"driv",
                "quarter": r"quarter|\b(?:jan|apr|jul|oct)\w*\s?[\u2013-]\s?(?:mar|jun|sep|dec)\b",
                "quarterly": r"quarter|\b(?:jan|apr|jul|oct)\w*\s?[\u2013-]\s?(?:mar|jun|sep|dec)\b"}
_GATE_ACRONYM = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2,5})s?(?![A-Za-z0-9])")


def gate_words(question: str) -> Dict[str, str]:
    """The question's own words the word gate counts, each with the pattern a piece must carry: words of four letters or more that are not
    common (by their family where the closed list has one, else as written), keyed in lower case; and the acronyms it writes in capitals,
    matched whole and keyed in capitals ("ETFs" is "ETF"). Pure: tested."""
    q = question or ""
    acronyms = {a.lower() for a in _GATE_ACRONYM.findall(q) if a not in ("US", "UK", "EU", "OK")}
    out = {w: _GATE_FAMILY.get(w, re.escape(w)) for w in _WORD.findall(q.lower())
           if w not in _COMMON and w not in acronyms and not (w.endswith("s") and w[:-1] in acronyms)}
    out.update({a.upper(): r"\b" + re.escape(a) + r"s?\b" for a in acronyms})       # in capitals: gate_need counts them as one word
    return out


def gate_need(words: Dict[str, str]) -> int:
    """How many of the gate's words a piece must carry: half, counting the acronyms (in capitals) as one word however many, so a comparison
    of PPF, EPF, NPS and ELSS is not held to all four, while each acronym a piece carries still counts. Pure: tested."""
    n = sum(1 for w in words if not w.isupper()) + (1 if any(w.isupper() for w in words) else 0)
    return (n + 1) // 2


def _relevant_main(rows: List[Dict[str, Any]], question: str) -> List[Dict[str, Any]]:
    """main's word gate (42717bc6e), as members have it with the explained answers off. Pure: tested."""
    words = {w for w in _WORD.findall((question or "").lower()) if w not in _COMMON}
    if not words:
        return rows
    need = (len(words) + 1) // 2

    def hits(p: Dict[str, Any]) -> int:
        body = f"{p.get('doc') or ''} {p.get('heading') or ''} {p.get('cite') or ''} {p.get('text') or ''}".lower()
        return sum(1 for w in words if w in body)

    def named_in_title(p: Dict[str, Any]) -> bool:
        title = f"{p.get('doc') or ''} {p.get('heading') or ''}".lower()
        return (any(re.search(r"\b" + re.escape(a) + r"\b", title) for a in anchors)
                and sum(1 for w in words if re.search(r"\b" + re.escape(single.get(w, w)), title)) >= 2)
    anchors = anchors_of(question)
    single = {a.lower(): a[:-1].lower() for a in _ANCHOR.findall((question or "").strip()) if _PLURAL_ACRONYM.fullmatch(a)}
    if my_money(question):
        rows = [p for p in rows if not str(p.get("link") or "").startswith("/learn/sectors/") or written_for(p, question)]
    return [p for p in rows if hits(p) >= need or named_in_title(p)]


def relevant(pieces: Sequence[Dict[str, Any]], question: str) -> List[Dict[str, Any]]:
    """OWN-AI (docs/finlit-ai/NO-KEY-READINESS.md W1, measured 22 Dec 2026: 330 of 549 no-model piece lists held no piece on the question's
    own words): the pieces carrying at least half of the question's own words (the same rule the drill measures, drill.on_topic), in their
    order. A question with no words of its own (or none given) keeps every piece. Pure: tested."""
    rows = [p for p in pieces if isinstance(p, dict)]
    if not main_rules():
        return _relevant_main(rows, question)           # main's word gate, with the switch off (the coordinator's ruling, 28 Dec 2026)
    words = gate_words(question)
    if not words:
        return rows
    need = gate_need(words)

    def hits(p: Dict[str, Any]) -> int:                # a source list names who published, never what the line is about (CUR-08: "Sources: RBI")
        text = re.split(r"\bSources?:\s", str(p.get("text") or ""), maxsplit=1)[0]
        body = f"{p.get('doc') or ''} {p.get('heading') or ''} {p.get('cite') or ''} {text}".lower()
        return sum(1 for rx in words.values() if re.search(rx, body))

    def named_in_title(p: Dict[str, Any]) -> bool:     # the recall check: the question's name or acronym and two of its words in the title
        title = f"{p.get('doc') or ''} {p.get('heading') or ''}".lower()
        return (any(re.search(r"\b" + re.escape(a) + r"\b", title) for a in anchors)
                and sum(1 for w, rx in words.items() if re.search(rx if w.isupper() else r"\b" + re.escape(single.get(w, w)), title)) >= 2)
    anchors = anchors_of(question)
    single = {a.lower(): a[:-1].lower() for a in _ANCHOR.findall((question or "").strip()) if _PLURAL_ACRONYM.fullmatch(a)}   # "nbfcs" -> "nbfc"
    if my_money(question):          # the member's own money: an industry report's pieces are not on it (PFT-01), unless written for it
        rows = [p for p in rows if not str(p.get("link") or "").startswith("/learn/sectors/") or written_for(p, question)]
    # a FAQ written for the question or one of its clauses (faq_reached) is on it, whatever words its answer repeats ("15% since 13 May 2026: a
    # 10% basic customs duty ..." answers "What is the import duty on gold, and how much gold does India import?")
    return [p for p in rows if hits(p) >= need or named_in_title(p) or faq_reached(question, p.get("heading"), p.get("link"))
            or asks_part_of(question, p)]


def asks_part_of(question: str, p: Dict[str, Any]) -> bool:
    """A Learn FAQ piece whose own question asks a part of the question in other words (part_not_held: "What is India's unemployment rate?"
    for ECO-13's "... in the latest labour force survey?"), without a name the question lacks. Pure: tested."""
    heading = " ".join(str(p.get("heading") or "").split())
    if not heading.endswith("?") or names_lacking_q(question, heading):
        return False
    return part_not_held(question, {"q": heading, "a": str(p.get("text") or "")}) is not None


def names_lacking_q(question: str, heading: str) -> bool:
    """A name or acronym in the FAQ's question that the question asked does not carry (faqlead's names_lacking, the shared rule)."""
    from .faqlead import names_lacking
    return bool(names_lacking(question, heading))


# OWN-AI (the coordinator, 24 Dec 2026, from B7's 623 run): PFT-01 "How big should my emergency fund be, and where should I keep it?" led with
# the Emergency Services sector (112 and 108 ambulances): the open search ranked it first on "emergency" and the word gate kept it ("funded"
# carries "fund"). The hand-read answers held the same pattern for TRD-21 (risk per trade: a minerals-trading report), BNK-16 (deposit
# insurance: the Banks report), PFT-10 (term cover: Life Insurance) and PRT-10 (a portfolio's XIRR: Insurance). A question about the member's
# own money (my, I, should I) that names no company, industry, sector or listed share is not answered by an industry report's pieces.
_MY = re.compile(r"\b(?:my|mine|i|i'm|i've|me|myself)\b", re.I)
_INDUSTRY_WORDS = re.compile(r"\b(?:compan(?:y|ies|y's)|industr\w*|sectors?|listed|stocks?|shares?|firms?|makers?|insurers|lenders|banks|"
                             r"producers|manufacturers|players|peers)\b", re.I)


def my_money(question: str) -> bool:
    """A question about the member's own money (my, I, should I ...) that names no company, industry, sector or listed share. Pure: tested."""
    q = question or ""
    return bool(_MY.search(q)) and not _INDUSTRY_WORDS.search(q)


_ANCHOR = re.compile(r"\b[A-Z][A-Z&]{1,6}s?\b|(?<!^)\b[A-Z][a-z]{2,}\b")
_PLURAL_ACRONYM = re.compile(r"[A-Z][A-Z&]{1,6}s")       # an acronym of capitals with a small plural "s": NBFCs, REITs, FIIs, PSUs


def anchors_of(question: str) -> set:
    """The names and acronyms a question carries (RBI, Fed, Nestle; "OMOs" as "omos" and "omo"), lower case; the first word of the question is not taken
    for a name, nor a common word that opens a later sentence ("What"). Pure: tested."""
    found = set(_ANCHOR.findall((question or "").strip()))
    plural = {a[:-1] for a in found if _PLURAL_ACRONYM.fullmatch(a)}     # "NBFCs" also anchors "NBFC" (a title says "NBFC"), never "Banks"
    return {a.lower() for a in found | plural} - _COMMON - {"how", "why", "who", "can", "the", "and", "are", "for"}


# OWN-AI (run 6 of the answer check, 23 Dec 2026): a Learn "questions people ask" piece is stored as its section's intro ("Short answers to what
# investors ask most about foreign and domestic flows.") then the answer, which often opens on a pronoun ("They bought a net ₹1,35,911.86 Cr in
# November 2026"). Pasted as it was, its first sentence was the intro, so the line read as about nothing: the on-topic guard and the grader
# (both read a line by its first sentence) scored MKT-17's exact answer 0 and the member got "not held". The intro is dropped and the piece's
# question leads, as the signed-in answer writes it (research.learn_lines), when the answer cannot stand without it: one that opens on a pronoun
# or on a word or three ("They bought ...", "Not directly.", "Mostly from prices."): "**Did foreign investors buy or sell in November 2026?** They
# bought ...". An answer that names its own subject keeps its own lead, so a question that only shares words with the member's ("What is WPI
# inflation now?" against "What do inflation expectation surveys show?") lends it no topic it does not have.
_FAQ_INTRO = re.compile(r"^\s*(?:\d+\s+)?short answers\b[^.]*\.\s*", re.I)
_NEEDS_QUESTION = re.compile(r"^(?:(?:it|its|they|their|them|these|those|this|that|he|she|both|neither|none|yes|no)\b|(?:\S+\s+){0,2}\S+[.!:](?:\s|$))",
                             re.I)


def piece_text(p: Dict[str, Any], question: str = "") -> str:
    """A Learn piece's text as a line opens: the section's intro left out, and an answer that needs its question led by it. A FAQ whose question
    is the member's (learn.search.is_asked, the rule the search leads it by) is led by it too (AI-CONTENT's finding, 23 Dec 2026: BNK-17,
    PRT-17, MKT-24, PEQ-17, MAC-10 and CTY-EU-02 had their own doc's FAQ as the top piece and got "not held": an answer that stands alone,
    "In the Nifty 50's last five years ...", never says "how often", so the on-topic guard read it as off the question). Pure: tested."""
    text = " ".join(str(p.get("text") or "").split())
    bare = _FAQ_INTRO.sub("", text)
    heading = " ".join(str(p.get("heading") or "").split())
    if bare and heading.endswith("?") and heading != str(p.get("section") or "").strip():
        if _NEEDS_QUESTION.match(bare):
            return f"**{heading}** {bare}"
        if question:
            from ..learn.search import is_asked
            if not main_rules():
                return f"**{heading}** {bare}" if is_asked(question, heading) else bare          # main's, with the switch off
            if faq_is_the_question(question, heading):
                return f"**{heading}** {bare}"
            # OWN-AI (the coordinator, 27 Dec 2026): a FAQ reached for the question (nearly its words, or one of its clauses) that is not the
            # question asked never leads as if it were: it opens with the closest-question sentence, faqlead's words, so the member sees
            # which question is answered ("Is my bank deposit insured, and up to how much?" ← "How much of my bank deposit is insured in India?")
            if is_asked(question, heading) or faq_reached(question, heading, p.get("link")):
                said = (answer_line(bare, heading) or bare).rstrip()  # the coordinator (27 Dec 2026): line one is the answer, which question
                return f"{said}{'' if said.endswith(('.', '?', '!')) else '.'} {CLOSEST_QUESTION.format(ask=heading)}"   # it answers after it
    return bare




def faq_is_the_question(question: str, heading: Any) -> bool:
    """A FAQ heading that is the question asked: word for word (case, spacing and the final "?" aside), or faqlead's straight rule, without a
    name or acronym in capitals that the question lacks ("Tata Motors Passenger Vehicles" for "Tata Motors"). Pure: tested."""
    def norm(x: Any) -> str:
        return " ".join(re.findall(r"[a-z0-9&%₹.]+", str(x or "").lower())).rstrip(".")
    if norm(question) and norm(question) == norm(heading):
        return True
    if not _faqlead_straight(str(question or ""), str(heading or "")):
        return False
    low_q = str(question or "").lower()
    return all(re.search(r"\b" + re.escape(x) + r"\b", low_q) for x in _heading_names(" ".join(str(heading or "").split())))


_LED = re.compile(r"\*\*([^*\n]{3,300}?\?)\*\* ")


def drop_asked(question: str, text: str) -> str:
    """The reply without the bold FAQ question a Learn line is led by when it is the member's own question (learn.search.is_asked): the member
    just asked it, so it only repeats. It stays when the reply would not read as on the question without it (ontopic.on_topic on the visible
    text, against the member's own question: B7 and the coordinator, 24 Dec 2026, never a hidden heading), and a FAQ question that is not the
    member's always stays (the line needs it). Pure: tested."""
    from ..learn.search import is_asked
    from .ontopic import ON_TOPIC, on_topic
    dropped = _LED.sub(lambda m: "" if is_asked(question, m.group(1)) else m.group(0), text or "")
    if dropped == text:
        return text
    return dropped if on_topic(question, dropped) >= ON_TOPIC else text


def _drop_in_parts(question: str, parts: Any) -> Any:
    """The shaped parts with the same questions dropped as the reply (once the reply was found on topic without them)."""
    from ..learn.search import is_asked
    cut = lambda x: _LED.sub(lambda m: "" if is_asked(question, m.group(1)) else m.group(0), x) if isinstance(x, str) else x   # noqa: E731
    if not isinstance(parts, dict):
        return parts
    return {k: ([cut(y) for y in v] if isinstance(v, list) else cut(v)) for k, v in parts.items()}


def piece_lines(pieces: Sequence[Dict[str, Any]], question: str = "") -> List[str]:
    """FinLit Learn pieces (doc, heading, as_of, text, cite, link) as plain lines with their cite, the most on-topic first. Pure: tested."""
    out: List[str] = []
    for p in on_topic(pieces, question)[:PIECES]:
        if not isinstance(p, dict) or not str(p.get("text") or "").strip():
            continue
        whole = piece_text(p, question)
        frame = re.search(r' FinLit answers this as: "[^\n]{3,300}?\?"$', whole)   # BNK-16 (run 6): the frame is never cut, only the answer
        words = (whole[:frame.start()] if frame else whole).split()
        if not words:
            continue
        text = " ".join(words[:TEXT_WORDS]) + ("…" if len(words) > TEXT_WORDS else "") + (frame.group(0) if frame else "")
        cite = p.get("cite") or " · ".join(str(x) for x in (p.get("doc"), p.get("heading"), p.get("as_of")) if x)
        link = str(p.get("link") or "")
        out.append(f"- {text} ({cite}" + (f", finlitventures.com{link}" if link.startswith("/") else "") + ")")
    return out


def piece_lines_all(pieces: Sequence[Dict[str, Any]]) -> List[str]:
    """Pieces as Learn lines in their own order, every one (the caller has capped them). Pure: tested."""
    out: List[str] = []
    for p in pieces:
        if isinstance(p, dict) and piece_text(p):
            link = str(p.get("link") or "")
            cite = p.get("cite") or " · ".join(str(x) for x in (p.get("doc"), p.get("heading")) if x)
            out.append(f"- {piece_text(p)} ({cite}" + (f", finlitventures.com{link}" if link.startswith("/") else "") + ")")
    return out


def plain_pieces(pieces: Any) -> List[Any]:
    """Learn pieces with their text as a reader sees it: some are stored HTML-escaped ("F&amp;O", "Oil &amp; Natural Gas"), which a member saw
    as written in the no-model answer (83 of 1,081 drilled answers, OWN-AI, 22 Dec 2026) and which hid "F&O" from the relevance gate and the
    on-topic guard (SEBI's F&O finding, TRD-20, read as off its subject). Unescaped once, here, before either reads them. Pure: tested."""
    out: List[Any] = []
    for p in pieces or []:
        if isinstance(p, dict):
            p = {k: (html.unescape(v) if isinstance(v, str) and k != "link" else v) for k, v in p.items()}
        out.append(p)
    return out


def facts_of(reads: Sequence[Tuple[str, Dict[str, Any], Any]], question: str = "") -> Tuple[List[str], List[Tuple[str, Dict[str, Any]]]]:
    """The readable facts of what an answer read (memory.tool_results_of), and the reads they came from. Company cards and Learn pieces (also
    inside a document search) become lines; other reads are left to their page links. Pure: tested."""
    lines: List[str] = []
    used: List[Tuple[str, Dict[str, Any]]] = []
    seen_cards: set = set()
    sections_shown = False
    for name, args, text in reads:
        env = _env(text)
        if not env or not isinstance(env.get("data"), dict):
            continue
        data = env["data"]
        if name == "get_company_card" and str(data.get("symbol") or "") not in seen_cards:
            got = card_lines(data, env.get("asOf"))
            if got:
                seen_cards.add(str(data.get("symbol") or ""))
                lines += ([""] if lines else []) + got
                used.append((name, args))
        elif name in ("screen_shareholding", "get_sector_history", "get_growth", "get_risk", "get_desk_stories", "get_deals_qips", "get_order_flow", "get_my_portfolio", "get_my_watchlists", "search_funds", "get_ipo_calendar", "list_etfs", "search_company_filings", "get_world_driver", "get_world_brief", "get_world_markets", "get_shareholding", "get_results_calendar", "get_official_monthly_data", "get_index_levels", "get_index_valuation", "get_rate_cut_moves", "get_sector_fpi_flows", "get_week_events", "get_sector_moves", "get_policy_meetings", "get_release") and data.get("lines"):
            # the shareholding screen's figures for the index and holders asked, with what it could not check: first, as read
            lines += ([""] if lines else []) + [str(x) for x in data["lines"]]
            used.append((name, args))
        elif name == "get_kpis" and data.get("lines"):
            # the Industry KPI registry's figures, each with its filing, date and page: first, as read
            lines += ([""] if lines else []) + ["From FinLit's KPI registry (company filings, each with its document and page):"] + \
                [str(x) for x in data["lines"]]
            used.append((name, args))
        elif name == "search_documents" and data.get("sections"):
            # the leads of the sections the question's topic names, from the docs of the industry it names: built for the question, so they
            # are not filtered by its words as the open search's pieces are
            got = piece_lines_all(data["sections"])
            # B7's dry run (23 Dec 2026, M6-01): a section picked only because its lead carries one of the question's words ("capacity" in the
            # cement risks lead: "... new capacity, slower building ...") is not built for the question. When every section shown is such a
            # one and the open search holds pieces on the question's subject ("Very. Leaving out Grasim ... the largest five ..."), those
            # lead and the sections follow them: the first line is the one a reader, and the answer check, read first.
            # OWN-AI (the coordinator, 24 Dec 2026, AI-CONTENT's finding, h2h M6-28): a Learn FAQ written for this very question (written_for:
            # its heading is the question, word for word), found by the open search, leads the sections whatever picked them: "Which companies
            # in the paints industry gained or lost market share ...?" read the paints report's "Scale and peers" lead while B89's answer,
            # returned first, never reached the reply. Only the written-for pieces join the sections then; the rest stay out, as before.
            first = []
            by_word = got and all(isinstance(x, dict) and x.get("by_word") for x in data["sections"])
            if got:
                for n2, a2, t2 in reads:
                    e2 = _env(t2)
                    d2 = e2.get("data") if e2 else None
                    if n2 == "search_documents" and isinstance(d2, dict) and not d2.get("sections") and isinstance(d2.get("learn"), list):
                        plain = plain_pieces(d2["learn"])
                        mine = [x for x in plain if written_for(x, question)]
                        if not mine and main_rules():      # a FAQ reached by a clause leads; the pieces on the question's subject still follow it (M6-1)
                            reached = [x for x in plain if isinstance(x, dict) and faq_reached(question, x.get("heading"), x.get("link"))]
                            mine = reached + [x for x in relevant(plain, question) if x not in reached] if reached else []
                        if mine or by_word:
                            first = piece_lines(mine or relevant(plain, question), question or str((a2 or {}).get("query") or ""))
                        if first:
                            used.append((n2, a2))
                        break
            if got:
                shown = set(first)
                lines += ([""] if lines else []) + ["From FinLit Learn:"] + first + [x for x in got if x not in shown]
                used.append((name, args))
                sections_shown = True
        elif name == "search_documents" and isinstance(data.get("learn"), list) and not sections_shown:
            # (when the sections of the industry the question names answered it, the open search's nearest pieces are not added beside them)
            # OWN-AI (NO-KEY-READINESS.md W1): only the pieces on the question's subject; with none, no Learn lines (the next rung says what
            # FinLit has). Asked without a question (a withdrawn or timed-out written answer), every piece read is kept, as before.
            got = piece_lines(relevant(plain_pieces(data["learn"]), question), question or str((args or {}).get("query") or ""))
            if got:
                lines += ([""] if lines else []) + ["From FinLit Learn:"] + got
                used.append((name, args))
    return lines, used


# The launch smoke set (25 Dec 2026, ask/smoke.py): with no model, the data rung showed the nearest facts even when none of them is about the
# measure asked (promoter pledging, a portfolio's beta, valuations against their history), so the reply read as an answer on another subject.
# The measures members ask for by name; when the question names one and no line shown carries it, the reply says so first, plainly.
SUBJECTS: Tuple[Tuple[str, re.Pattern], ...] = tuple((label, re.compile(p, re.I)) for label, p in (
    ("promoter pledging", r"\bpledg\w*"),
    ("beta", r"\bbetas?\b"),
    ("correlation", r"\bcorrelat\w*"),
    ("valuations against their own history", r"\bvaluations?\b[^.?]*\bhistor\w*|\bhistor\w*\b[^.?]*\bvaluations?\b"),
    ("guidance against results", r"\bguidance\b"),
    ("expected credit loss stages", r"\bstage [123]\b|\becl\b|\bexpected credit loss\w*"),
    ("EPS growth", r"\beps\b|\bearnings per share\b"),
    ("net interest margin", r"\bnims?\b|\bnet interest margins?\b"),
    ("face value", r"\bface[- ]values?\b"),     # OWN-AI (B7's set 4, Q10): not on the company card; where it is printed is said (WHERE_PRINTED)
    ("CASA ratio", r"\bcasa\b"),
    ("market share", r"\bmarket shares?\b"),
    ("value of new business margin", r"\bvnb\b|\bvalue of new business\b"),
    ("solvency ratio", r"\bsolvency\b"),
    ("realisation per tonne", r"\breali[sz]ations?\b|\bper tonne\b"),
    ("electric vehicle share", r"\belectric vehicles?\b|\bev share\b|\bev penetration\b"),
    # OWN-AI (#873 M6-14, M6-15): the sections an industry question reads may carry other figures; these measures are named when none carries them
    ("US FDA warning letters or import alerts", r"\bwarning letters?\b|\bimport alerts?\b"),
    ("the PLI scheme", r"\bpli\b|\bproduction[- ]linked incentives?\b"),
))
UNHELD = "FinLit's data read for this holds nothing on {what}; the nearest facts it has follow."

# OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's group D): what FinLit does not keep at all, checked against its tables,
# tools and Learn docs (ask/coverage.FAMILIES and the 59 FinLit AI tools), each said by name in place of the general "does not hold a figure"
# line, so the member learns what is missing and that nothing was guessed. Only what was checked is here: F&O build-up (the Trading Lab's
# Order Flow), bulk and block deals, index and rupee series and the Global Desk's stories ARE kept and are not listed.
NOT_KEPT: Tuple[Tuple[str, str, re.Pattern], ...] = tuple((group, what, re.compile(p, re.I)) for group, what, p in (
    ("estimates", "analysts' estimates, consensus forecasts or target prices",
     r"\banalysts?\b[^.?]{0,80}\b(?:cover\w*|estimates?|targets?|ratings?)\b|\bconsensus (?:estimates?|forecasts?)\b|\btarget prices?\b|"
     r"\brange of estimates\b"),
    ("global indicators", "outside nowcasts such as the Atlanta Fed's GDPNow", r"\bgdpnow\b|\bnowcasts?\b"),
    ("private deals", "startup and venture funding records (funding rounds, unicorn counts, exits)",
     r"\bunicorns?\b|\bventure (?:capital|funding)\b|\bstartup funding\b|\bfirst funding\b|\bfunding rounds?\b"),
    ("private deals", "a list of private equity deals", r"\b(?:largest|biggest|top) (?:pe|private equity) deals?\b|\b(?:pe|private equity|buyout) deals\b"),
    ("single facts", "freight-rate or shipping-time series", r"\bfreight(?:[- ]rates?)?\b|\bshipping (?:times|costs|rates)\b|\bcontainer rates?\b"),
    ("single facts", "cement demand split by end use (housing, infrastructure, industry) or India's total cement tonnage; the listed makers' own "
     "sales volumes, where FinLit holds them, are those companies' volumes, not the market's",
     r"\bcement\b[^?]{0,80}\bend[- ]uses?\b|\bcement demand by\b"),
))
# every gap is bounded ([^?]{0,80}, never [^?]*): an unbounded gap before a word that may not follow is quadratic on a long question
# a question about what a term means ("What is private equity, and how is it different from venture capital?", "Should I trust a target
# price?") asks no figure, so it is never told a figure is not kept
_CONCEPT_ASK = re.compile(r"^\s*(?:what (?:is|are) (?!the\b)(?:a |an )?[a-z' -]{2,40}(?:,|\?| and how)|should i\b|explain\b)|"
                          r"\bwhat (?:does|do) [^?]{0,40}\bmean\b", re.I)
NOT_KEPT_LINE = "FinLit does not keep {what}, so this is not answered from its data; nothing is guessed."


def not_kept(question: str) -> Optional[str]:
    """The line naming what FinLit does not keep that the question asks, or None (also for a question about what a term means). Pure:
    tested."""
    q = question or ""
    if _CONCEPT_ASK.search(q):
        return None
    hit = next((what for _, what, rx in NOT_KEPT if rx.search(q)), None)
    return NOT_KEPT_LINE.format(what=hit) if hit else None


def faq_answers(question: str, lines: Sequence[str]) -> bool:
    """AI-CONTENT (23 Dec 2026, h2h ECO-03): a line shown is a Learn FAQ written for this very question (its citation ends "› Questions people ask
    › <the question>", case and spacing aside), so FinLit does hold the answer and the NOT_KEPT line ("FinLit does not keep outside nowcasts
    ...") is not said above it. Pure: tested."""
    def norm(x: str) -> str:
        return " ".join(str(x or "").lower().split()).rstrip("?").strip()
    q = norm(question)
    if not q:
        return False
    for line in lines:
        # up to the cite's " · <date>" (a question may hold brackets: B7's review, 23 Dec 2026); else up to the first "·" or ")". The question
        # is bounded at 200 characters (OWN-AI's review of #2522): a line with no date after the marker is not scanned to its end at every "·"
        got = re.findall(r"› Questions people ask › (.{1,200}?) · \d{1,2} [A-Z][a-z]{2} \d{4}", line or "") or \
            re.findall(r"› Questions people ask › ([^·()]+?)\s*(?:·|\))", line or "")
        if any(norm(g) == q for g in got):
            return True
        led = re.match(r"^- \*\*([^*\n]{3,300}?\?)\*\* (.{1,1500}?)(?: \(FinLit|$)", line or "")
        if main_rules() and led and part_not_held(question, {"q": led.group(1), "a": led.group(2)}) is not None and not names_lacking_q(question, led.group(1)):
            return True                 # B7 (27 Dec 2026, ECO-13): the FAQ that leads asks a part of the question in other words: written for it
    return False


# OWN-AI (B7's set 4, Q10, 26 Dec 2026): a measure FinLit does not hold whose home is known is said with where a member finds it
WHERE_PRINTED: Dict[str, str] = {
    "face value": "every quarterly results filing prints it beside the paid-up equity share capital, as do the company's annual report and the "
                  "stock exchange's company page",
}
UNHELD_MEANING = "{term}, as FinLit's Glossary defines it: {meaning} [FinLit Glossary: {term}]"
_TERM_LEAD = re.compile(r"(?:what(?:'s|\s+is|\s+are)|explain|define)(?:\s+(?:an?|the))?(?:\s+(?:term|meaning\s+of|concept\s+of))?", re.I)
_TERM_MEAN = re.compile(r"what\s+(?:does|do)(?:\s+(?:an?|the))?", re.I)


def asks_meaning(question: str, label: str) -> bool:
    """The question asks what the measure itself means: it follows "what is (a)", "explain" or "define" directly, or "what does <it> mean"
    ("What is a net interest margin, X's report keeps using it?"), never a company's figure ("What is HDFC Bank's net interest margin?",
    "What is the face value of TCS?").
    Pure: tested."""
    rx = dict(SUBJECTS).get(label)
    q = question or ""
    m = rx.search(q) if rx else None
    if not m:
        return False
    before, after = q[:m.start()], " ".join(q[m.end():].split())     # whitespace collapsed once: no \s run is matched below (CodeQL)
    if re.match(r"(?:ratio )?(?:of|for|at|in) \S", after, re.I):        # "the face value of TCS": one company's figure
        return False
    before = before.strip()         # stripped here, never matched by \s* then \s+ (the regex-time check: quadratic on a run of spaces)
    return bool(_TERM_LEAD.fullmatch(before) or (_TERM_MEAN.fullmatch(before) and re.match(r"(?:ratio )?mean\b", after, re.I)))


def _glossary_of(label: str) -> Optional[Dict[str, Any]]:
    try:
        from .cards import term_of
        t = term_of(label)
    except Exception:  # noqa: BLE001  (the Glossary not read: the plain gap line, as before)
        return None
    return t if t and str(t.get("meaning") or "").strip() else None


_FACE_TO = re.compile(r"(?:to|into)\s+(?:rs\.?|₹|inr)\s*(\d+(?:\.\d+)?)", re.I)


def _face_day(iso: Any) -> str:
    try:
        return _dt.date.fromisoformat(str(iso)[:10]).strftime("%-d %b %Y")
    except Exception:  # noqa: BLE001
        return str(iso or "")


def _face_money(v: Any) -> str:
    f = float(v)
    return f"₹{f:g}"


# B7's review of #2697 (26 Dec 2026): the Glossary lead was only for the measures in SUBJECTS; "What is a combined ratio? Raksha General
# Insurance reports it." got the bare price card. The term of any definition-shaped question is looked up (the shapes of B7's
# companyexplain.concept_term, the term ending at a comma or semicolon: "What is average selling price, as Rath Motors uses it?"). Every gap
# is bounded ({1,60}), so the pattern stays linear on a long question (tests/test_ladder_regex_time_own.py).
_CONCEPT_TERM = re.compile(
    r"^\s*(?:what\s+(?:does|do)\s+(?P<a>[^?.!,;]{1,60}?)\s+(?:mean|stand\s+for)\b|what\s+is\s+meant\s+by\s+(?P<b>[^?.!,;]{1,60})|"
    r"(?:define|meaning\s+of|explain(?:\s+the\s+(?:term|concept|idea)(?:\s+of)?)?)\s+(?P<c>[^?.!,;]{1,60})|"
    r"what(?:'s|\s+is|\s+are)\s+(?P<d>[^?.!,;]{1,60}?)\s*(?:[?,;]|$))", re.I)


def concept_term(question: str) -> Optional[str]:
    """The term a definition-shaped question asks about ("What does ANDA mean?", "What is working capital? I saw it in X's report"), its
    article taken off, or None. Whether it is a Glossary term is the caller's look-up. Pure: tested."""
    m = _CONCEPT_TERM.match(" ".join((question or "").split()))      # whitespace collapsed once: a run of tabs never meets \s+ then \s* (CodeQL)
    if not m:
        return None
    t = next((g for g in m.groups() if g), "") or ""
    t = re.sub(r"^(?:an?|the)\s+", "", t.strip(), flags=re.I).strip(" '\"")
    t = _PLAIN_TAIL.sub("", t).strip() if main_rules() else t        # run 8 (BNK-19): "Basel III capital rules in plain words" asks Basel III's rules
    return t or None


_PLAIN_TAIL = re.compile(r"\s(?:in\s(?:plain|simple|layman'?s|easy)\s(?:words|terms|english|language)|simply|explained)$", re.I)
# a name at the start of a term, then lowercase words only ("Basel III capital rules"): the name is the Glossary's term
_LEADING_NAME = re.compile(r"^((?:[A-Z][\w&-]{0,20}|[IVX]{1,4}|\d{1,4})(?:\s(?:[A-Z][\w&-]{0,20}|[IVX]{1,4}|\d{1,4})){0,3})(?:\s[a-z][\w-]{0,20}){1,4}$")


_RULES_WORD = re.compile(r"\s(?:rules|norms|framework|regulations|requirements|standards)$", re.I)


_CONTEXT = re.compile(r"^(.{2,40}?) (?:in|on|for|of) (?:the |a |an )?([a-z][a-z -]{2,30}?)$", re.I)
_CONTEXT_WORDS = {"banking": ("bank", "loan", "lend", "deposit"), "banks": ("bank", "loan", "lend"), "futures": ("future", "derivative"),
                  "options": ("option", "derivative"), "stock market": ("share", "stock", "market"), "mutual funds": ("fund",)}


def _term_in_context(term: str) -> Optional[Dict[str, Any]]:
    """#2900 i: "NPA in banking" is the Glossary's NPA when its meaning speaks of that context (a bank, a loan); "lot size in futures" is
    never the IPO's lot, whose meaning says nothing of futures. Pure over the Glossary file: tested."""
    m = _CONTEXT.match(" ".join(str(term or "").split()))
    if not m:
        return None
    t = _glossary_of(m.group(1))
    if not t:
        return None
    ctx = m.group(2).lower().strip()
    said = (str(t.get("term") or "") + " " + str(t.get("meaning") or "")).lower()
    stems = _CONTEXT_WORDS.get(ctx) or tuple(w[:5] for w in re.findall(r"[a-z]{3,}", ctx))
    return t if any(x in said for x in stems) else None


def asked_x_on_y(question: str) -> Optional[Tuple[str, str]]:
    """(X, Y) for "What is (the) X on/in/for Y?" when Y is a thing ("GST on gold", "lot size in futures", "NPA in banking"), never a place,
    a time or the member ("in India", "in 2026", "for me"). Pure: tested."""
    m = re.match(r"^\s{0,3}what(?:'s| is| are) (?:the |an? )?([a-z][\w/&-]{1,20}(?: [a-z][\w/&-]{1,20}){0,2}) (?:on|in|for) (?:the |an? )?"
                 r"([a-z][\w-]{2,20}(?: [a-z][\w-]{2,20})?)\s{0,3}\?$", " ".join(str(question or "").split()), re.I)
    if not m:
        return None
    y = m.group(2).lower()
    if re.search(r"\b(?:india|indian|world|us|me|my|now|today|this|last|next|year|month|week|quarter|\d{4})\b", y):
        return None
    return m.group(1), m.group(2)


def meaning_in_context_leads(lines: Sequence[str], question: str) -> List[str]:
    """#2900 i: "What is NPA in banking?" asks the meaning of NPA where it is used: the Glossary's meaning leads (when it speaks of that
    context, _term_in_context), then the figures found. Any other question: the lines as they are. Pure over the Glossary file: tested."""
    got = asked_x_on_y(question)
    t = _term_in_context(f"{got[0]} in {got[1]}") if got else None
    if not t:
        return list(lines)
    line = f"- {t['term']}: {str(t.get('meaning') or '').strip()} (FinLit Glossary: {t['term']}, finlitventures.com/glossary#{t.get('id')})"
    rest = [x for x in lines if x.startswith("- ") and "(FinLit Glossary: " + str(t["term"]) not in x]
    return ["From FinLit Learn:", line] + rest


def x_on_y_gate(lines: Sequence[str], question: str) -> List[str]:
    """#2900 i: for "What is X on/in Y?", a line goes unless it speaks of both X and Y ("GST on gold" is never GST collections, nor gold's
    import duty; "lot size in futures" is never the IPO's lot); the Glossary's own meaning line of X in Y stays. Pure: tested."""
    got = asked_x_on_y(question)
    if not got:
        return list(lines)
    x, y = got
    xs = [w[:5].lower() for w in re.findall(r"[A-Za-z/&]{2,}", x)]
    ys = list(_CONTEXT_WORDS.get(y.lower()) or tuple(w[:5].lower() for w in re.findall(r"[a-z]{3,}", y.lower())))
    keep = []
    for line in lines:
        if not line.startswith("- "):
            keep.append(line)
            continue
        low = line.lower()
        if all(w in low for w in xs) and any(w in low for w in ys):
            keep.append(line)
    return keep if any(k.startswith("- ") for k in keep) else []


def _glossary_or_name(term: str) -> Optional[Dict[str, Any]]:
    """The Glossary's entry for the term, else for the name it starts with when only lowercase words follow and the term ends on a rules
    word ("Basel III capital rules": Basel III); never for a lowercase start ("working capital" is never "working") nor another thing asked
    of the name ("Nifty 50 rebalancing schedule"). Pure over the Glossary file: tested."""
    t = _glossary_of(term)
    if t:
        return t
    t = _term_in_context(term)
    if t:
        return t
    m = _LEADING_NAME.match(term or "")
    if not m or not _RULES_WORD.search(term):
        return None                   # "Nifty 50 rebalancing schedule" asks a schedule, never what the Nifty 50 is
    t = _glossary_of(m.group(1))
    tail = re.findall(r"[a-z][\w-]{0,20}", term[m.end(1):])[:-1]           # "capital" of "capital rules"
    said = str((t or {}).get("meaning") or "").lower()
    if not t or any(w[:5] not in said for w in tail):
        return None                   # "SEBI margin rules": the meaning of SEBI says nothing of margins
    return t


UNHELD_REGISTRY = "{term}, as FinLit's KPI registry defines it: {meaning} [FinLit KPI registry: {term}]"
UNHELD_NO_ENTRY = "FinLit's Glossary holds no entry for {term} yet, so its meaning is not given here; the nearest facts FinLit has follow."


def _asked_term(question: str, named: bool = False) -> Optional[str]:
    """The term asked, or None when the question asks a figure: "HDFC Bank's NIM", "the face value of TCS", the member's own ("the Sharpe ...
    of my portfolio", PRT-11), or "the <measure>" asked about a named company ("What is the promoter holding, and how much is pledged?" on a
    company's page, COM-30)."""
    term = concept_term(question)
    if not term or re.search(r"'s\b|\b(?:of|for)\s+\S", term, re.I) or re.search(r"\b(?:my|mine)\b", question or "", re.I):
        return None
    if named and re.match(r"what(?:'s| is| are) the ", " ".join((question or "").split()), re.I):   # collapsed once (CodeQL)
        return None
    return term


_MEANING_SAID = re.compile(r"^(.{2,120}?), as FinLit's (?:Glossary|KPI registry) defines it: (.)")


def meaning_lead(question: str, lines: Sequence[str], defined: Optional[Dict[str, Any]] = None, named: bool = False,
                 industry: Optional[str] = None) -> Optional[str]:
    """Said first when the question asks what a term means: the Glossary's meaning; else the Industry KPI registry's definition (registry_def);
    else, when term_meaning_of found the term names no company (`defined`), that the Glossary holds no entry for it.
    None when no term is asked, when a line shown already gives the meaning, or when nothing was looked up (a company name or a phrase is
    never told it has no entry). Pure over the Glossary file: tested."""
    term = _asked_term(question, named)
    if not term:
        return None
    shown = "\n".join(lines).lower()
    t = _glossary_or_name(term) if main_rules() else _glossary_of(term)
    if t:
        meaning = str(t["meaning"]).strip()
        return None if meaning[:60].lower() in shown else UNHELD_MEANING.format(term=t["term"], meaning=meaning) + " The nearest facts FinLit has follow."
    r = registry_def(term, industry=industry)
    if r:
        meaning = r["meaning"]
        return None if meaning[:60].lower() in shown else UNHELD_REGISTRY.format(term=r["term"], meaning=meaning) + " The nearest facts FinLit has follow."
    if defined and defined.get("none"):
        return UNHELD_NO_ENTRY.format(term=term)
    return None


def _norm_term(x: Any) -> str:
    return " ".join(re.sub(r"s\b", "", w) for w in re.findall(r"[a-z0-9]+", str(x or "").lower()))


# the coordinator's review of #2697: a registry name is matched whole, never as a part ("loan" is not "Stage 1 loans", "rate" not "Average room
# rate"): the whole name, the name without its bracket, the abbreviation in the bracket, or the name less one of these trailing words
_REG_TAIL = ("filed", "reported", "approved", "launched")


def _reg_forms(name: str) -> set:
    base = re.sub(r"\s*\([^()]*\)\s*$", "", name).strip()
    forms = {name, base, *re.findall(r"\(([^()]+)\)", name)}
    words = base.split()
    if len(words) > 1 and words[-1].lower() in _REG_TAIL:
        forms.add(" ".join(words[:-1]))
    return {_norm_term(f) for f in forms if _norm_term(f)}


def registry_def(term: str, kpis: Optional[Sequence[Any]] = None, industry: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The Industry KPI registry measure the term names ("average selling price" is "Average selling price (ASP)", "ANDA" is "ANDAs filed",
    "combined ratio"), matched whole (_reg_forms), with its definition; across every industry unless `kpis` [(industry key, industry name,
    kpi)] is given. Several industries define it: the named company's industry (`industry`, a registry key) when it is one of them, else the
    first, with its industry named. Pure: tested."""
    want = _norm_term(term)
    if not want:
        return None
    if kpis is None:
        from ..kpireg import registry as R
        kpis = [(ind.key, ind.name, k) for ind in R.INDUSTRIES for k in ind.kpis]
    hits = []
    for ind_key, ind_name, k in kpis:
        name, d = str(getattr(k, "name", "") or ""), str(getattr(k, "definition", "") or "").strip()
        if d and name and want in _reg_forms(name):
            hits.append((ind_key, ind_name, name, d))
    if not hits:
        return None
    own = [h for h in hits if industry and h[0] == industry]
    if own:
        return {"term": own[0][2], "meaning": own[0][3]}
    _, ind_name, name, d = hits[0]
    if len({h[3] for h in hits}) > 1:
        name = f"{name} (for {ind_name})"
    return {"term": name, "meaning": d}


def company_industry(reads: Sequence[Tuple[str, Dict[str, Any], Any]], who: Sequence[str]) -> Optional[str]:
    """The registry industry key of the one company named, from its company card's classification (NSE basic industry, industry, sector);
    None when not exactly one company is named or its card was not read. Pure: tested."""
    syms = list(dict.fromkeys(str(x).upper() for x in who if x))
    if len(syms) != 1:
        return None
    env = next((_env(t) for n, a, t in reads if n == "get_company_card" and str((a or {}).get("symbol") or "").upper() == syms[0]), None)
    data = (env or {}).get("data") if isinstance(env, dict) else None
    if not isinstance(data, dict):
        return None
    vals = set()
    for part in (data.get("classification"), data.get("profile")):
        if isinstance(part, dict):
            vals |= {str(v) for k, v in part.items() if k in ("sector", "industry", "basic_industry", "basicIndustry", "macro") and v}
    from ..kpireg import registry as R
    return next((ind.key for ind in R.INDUSTRIES if any(v in vals for _, v in ind.levels)), None)


async def term_meaning_of(gw: Any, question: str, who: Sequence[str], until: float) -> Optional[Dict[str, Any]]:
    """For a term asked in a definition shape that neither the Glossary nor the KPI registry holds, in a question that names a company ("What
    does ANDA mean? Dhanvantari Labs keeps filing them"): {"none": True} when the term itself names no company (companies.find), so the reply
    says the Glossary holds no entry for it. Never for a question naming no company: "What is India VIX now" or "What is the dollar-rupee rate
    today" ask a figure, not a term (the 623-question bank). None otherwise, or when the index cannot be read in time; never raises."""
    term = _asked_term(question, bool(who))
    if not who or not term or _glossary_of(term) or registry_def(term):
        return None

    async def read() -> Optional[Dict[str, Any]]:
        from . import companies as C
        names, symbols = await C.load(gw)
        if not names or C.find(term, names, symbols, limit=1):
            return None             # the index not read, or the "term" is a company: never told it has no entry
        return {"none": True}
    try:
        return await asyncio.wait_for(read(), timeout=max(0.5, min(3.0, until - time.monotonic())))
    except Exception:  # noqa: BLE001
        return None


def _own_lead(gap: str) -> bool:
    """The gap line is one this rung wrote from a definition or a filing (meaning_lead, face_line), not a "holds nothing" line. Pure."""
    return any(x in gap for x in (" as FinLit's Glossary defines it:", " as FinLit's KPI registry defines it:", "'s shares have a face value of ")) \
        or gap.startswith("FinLit's Glossary holds no entry for ")


def face_line(face: Dict[str, Any], today: Optional[_dt.date] = None) -> str:
    """The face value FinLit read from the company's latest results filing (resultsread: filing_statement_rows.row["faceValue"]), with the
    filing's date, page and link; a split recorded after that filing is said, and a new face value only when the split's own row gives it
    (never worked out). Nothing about value or price. Pure: tested."""
    sym = str(face.get("symbol") or "The company").upper()
    cite = ", ".join(x for x in (f"results filing, {_face_day(face.get('filed') or face.get('periodEnd'))}",
                                 f"page {face['page']}" if face.get("page") else "", str(face.get("link") or "")) if x)
    line = f"{sym}'s shares have a face value of {_face_money(face['value'])} each [{cite}]."
    # the coordinator's review (26 Dec 2026): the new face value comes from the LATEST split that has happened; a split dated after today is
    # announced, not effective, and is said as recorded for its date
    from .service import IST
    day = (today or _dt.datetime.now(IST).date()).isoformat()
    splits = sorted((x for x in face.get("splits") or [] if x.get("date")), key=lambda x: str(x.get("date")))
    done = [x for x in splits if str(x["date"])[:10] <= day]
    ahead = [x for x in splits if str(x["date"])[:10] > day]
    if done:
        sp = done[-1]
        many = f" (the latest of {len(done)})" if len(done) > 1 else ""
        line += (f" Its corporate actions record a stock split dated {_face_day(sp.get('date'))}{many}, after that filing, so this figure is from "
                 f"before the split")
        got = _FACE_TO.search(f"{sp.get('ratio') or ''} {sp.get('title') or ''}")
        line += f"; the split's record gives the new face value as {_face_money(got.group(1))}." if got else "."
    if ahead:
        line += f" A stock split is recorded for {_face_day(ahead[0].get('date'))}, which has not happened yet; the figure is the one before it."
    return line


def unheld(question: str, lines: Sequence[str], face: Optional[Dict[str, Any]] = None,
           defined: Optional[Dict[str, Any]] = None, named: bool = False, industry: Optional[str] = None) -> Optional[str]:
    """The line said first when the question names a measure (SUBJECTS) that no line shown carries; None when every measure named is there.
    OWN-AI (B7's set 4, 26 Dec 2026): a question about what one measure means ("What is a net interest margin, X's report keeps using it")
    asks no figure, so it is never told FinLit "holds nothing on" it when the Glossary explains the term: the Glossary's meaning leads instead
    (Q9). Face value (Q10): the figure from the company's latest results filing when `face` carries it (face_value_of, read only when the
    question names face value and one company), else not held with where it is printed (WHERE_PRINTED); its Glossary meaning follows.
    Pure over the Glossary file: tested."""
    body = "\n".join(lines)
    missing = [label for label, rx in SUBJECTS if rx.search(question or "") and not rx.search(body)]
    if not (missing == ["face value"] and face and face.get("value")):
        lead = meaning_lead(question, lines, defined, named, industry)  # any term asked in a definition shape (B7's review), SUBJECTS or not
        if lead:
            return lead
    if not missing:
        return None
    if len(missing) == 1:
        t = _glossary_of(missing[0])
        if missing[0] == "face value" and face and face.get("value"):          # held in the company's results filing (the coordinator, 26 Dec)
            return face_line(face) + (" " + UNHELD_MEANING.format(term=t["term"], meaning=str(t["meaning"]).strip()) if t else "")
        if t and asks_meaning(question, missing[0]):
            return UNHELD_MEANING.format(term=t["term"], meaning=str(t["meaning"]).strip()) + " The nearest facts FinLit has follow."
        if missing[0] in WHERE_PRINTED:
            line = f"FinLit's data read for this holds nothing on {missing[0]} ({WHERE_PRINTED[missing[0]]}); the nearest facts it has follow."
            return line + (" " + UNHELD_MEANING.format(term=t["term"], meaning=str(t["meaning"]).strip()) if t else "")
    what = missing[0] if len(missing) == 1 else ", ".join(missing[:-1]) + " or " + missing[-1]
    return UNHELD.format(what=what)


def describe_only(lines: List[str]) -> List[str]:
    """Every line passes the same advice check as a written answer (service.reads_like_advice); a line that does not is left out."""
    from .service import answer_reads_like_advice
    return [x for x in lines if not x.strip() or not answer_reads_like_advice(x)]


def asked_about(question: str) -> str:
    """OWN-AI: what was asked about, named in "what FinLit has" (the question itself, trimmed), so the reply says what it has no figure for
    and never reads as an answer on another subject. Pure: tested."""
    q = " ".join((question or "").split())
    if not q:
        return ""
    return f' on "{q[:157] + "…" if len(q) > 160 else q}"'


_PHRASE_END = set("of and or to the a an its their with right showing".split())
_PHRASE_NEXT = set("in on for over before after at between with under from by across this next during ? , now today".split())
_PHRASE_VAGUE = {"the data", "the outlook", "the market", "the company", "the stock", "the spread", "the risks", "management"}


def asked_subject(question: str) -> str:
    """What an honest reply says it does not hold, by its subject (the coordinator, 27 Dec 2026: never the whole question quoted back): the
    Glossary term the question names, else the X of a "What is/are/was X ...?" question when it ends cleanly (the next word a preposition,
    a time word or the end); "" when neither reads cleanly, and the line then names no subject. Pure apart from the Glossary: tested."""
    try:
        from .nearest import glossary_term
        from .asksubject import speaks_of, subject
        t = glossary_term(question)
        subj = subject(question)
        xy = asked_x_on_y(question) if branch_rules() else None
        unfit = bool(xy) and _term_in_context(f"{xy[0]} in {xy[1]}") is None     # #2900 i: the IPO's lot is no subject of "lot size in futures"
        if t and str(t.get("term") or "").strip() and subj and speaks_of(str(t["term"]), subj) and _heads(question, str(t["term"])) and not unfit:
            return str(t["term"]).strip()             # the term is the thing asked about, not a word beside it (core PCE is not the CPI)
    except Exception:  # noqa: BLE001
        pass
    q = " ".join((question or "").split())
    if not re.match(r"^(?:what|which)\s+(?:is|are|was|were)\s", q, re.I):
        return ""
    from .faqlead import subject_of
    phrase = subject_of(q).strip()
    for end in (" now", " today"):                              # plain string code (CodeQL: no "\s+...$" pattern)
        if phrase.lower().endswith(end):
            phrase = phrase[:-len(end)].strip()
    if not phrase or "," in phrase or phrase.lower() in _PHRASE_VAGUE or phrase.split()[-1].lower() in _PHRASE_END \
            or phrase.split()[0].lower().endswith("ing"):    # "driving LNG prices" is no subject
        return ""
    at = q.find(phrase)
    after = q[at + len(phrase):].strip() if at >= 0 else ""
    xy = asked_x_on_y(question) if branch_rules() else None
    if xy and phrase.lower().endswith(xy[0].lower()) and re.match(r"(?:on|in|for)\s", after, re.I):
        return f"{phrase} {after.rstrip(' ?')}"                    # "the GST on gold", never "the GST" (#2900 i)
    if branch_rules() and re.fullmatch(r"(?:the|a|an)\s(?:limit|cap|rule|ceiling|floor|threshold|level|size)", phrase, re.I):
        whole = re.match(r"((?:on|for|of)\s[a-z][a-z -]{2,60}?)\s{0,2}\??$", after, re.I)
        if whole:
            return f"{phrase} {whole.group(1)}"               # "the limit on promoter pledging", never "the limit" (#2900)
    nxt = re.match(r"[?,]|[A-Za-z]+", after)
    return phrase if not after or (nxt and nxt.group(0).lower() in _PHRASE_NEXT) else ""


def _heads(question: str, term: str) -> bool:
    """Whether a Glossary term is what the question's first clause asks about: named there (whole, or its acronym), never as the measure
    something else is set against ("debt to GDP", "GDP per capita")."""
    from .asksubject import _FIRST_CLAUSE
    first = _FIRST_CLAUSE.split(question or "", maxsplit=1)[0].lower()
    keys = [k.strip().lower() for k in re.findall(r"\(([^()]{2,20})\)", term)] + [drop_brackets(term).strip().lower()]
    for k in [x for x in keys if x]:
        for k2 in [x.strip() for x in k.split("/") if x.strip()]:
            m = re.search(r"(?<![a-z])" + re.escape(k2) + r"(?![a-z])", first)
            if m and not re.search(r"\b(?:to|against|with|per|than|relative to)\s{1,3}$", first[:m.start()]) \
                    and not re.match(r"\s{1,3}per\b", first[m.end():]):
                return True
    return False


def _glossary_named(question: str, phrase: str) -> bool:
    try:
        from .nearest import glossary_term
        t = glossary_term(question)
    except Exception:  # noqa: BLE001
        return False
    return bool(t) and str(t.get("term") or "").strip() == phrase


def _have_line(question: str, subject_said: bool = False) -> str:
    """The honest reply's line one with the explained answers on: what is not held, by its subject, in one sentence, a whole phrase
    (answergeneral.tidy_not_held, the coordinator's #2873 review, point 4). "FinLit doesn't hold X." only when a search of the Glossary
    (terms and aliases) and of every Learn FAQ question finds nothing on X (found_on_pages); else the plain sentence, with that page linked
    by have_text (the coordinator, 28 Dec 2026, #2873 point B)."""
    from .answergeneral import plain_gap, tidy_not_held
    return plain_gap(question, tidy_not_held(_have_said(question, subject_said)))


def _have_reply_line(question: str, subject_said: bool = False) -> str:
    """_have_line as the reply says it: "FinLit doesn't hold X." only when found_on_pages finds nothing on X; else the plain sentence, the
    page linked by have_text (the coordinator, 28 Dec 2026, #2873 point B)."""
    line = _have_line(question, subject_said)
    m = re.match(r"FinLit doesn't hold (?:an explanation of |an answer on )?(.{2,200}?)\.$", line)
    if m and not line.startswith(PLAIN_NOT_HELD[:-1]) and found_on_pages(question, m.group(1)):
        return PLAIN_NOT_HELD
    return line


PLAIN_NOT_HELD = "FinLit doesn't hold an answer to this question."
_FOUND_STOP = frozenset("the an a of on in for to and or is are was what how why which who when where explanation answer this that its it whether if "
                        "india india's indian now today current latest right".split())


def _found_words(x: str) -> List[str]:
    return [w for w in (t.lower().strip("'’") for t in re.findall(r"[A-Za-z][A-Za-z'’-]{1,30}", x or ""))
            if w not in _FOUND_STOP and (len(w) >= 3 or w.isupper())]


def _no_bracket(text: str) -> str:
    """The text without its first bracket ("EMI (equated monthly instalment)": "EMI"), whitespace collapsed; plain string code (CodeQL)."""
    flat = " ".join(str(text or "").split())
    a = flat.find("(")
    b = flat.find(")", a + 1) if a >= 0 else -1
    if a < 0 or b < 0 or b - a > 81:
        return flat
    return " ".join((flat[:a] + " " + flat[b + 1:]).split())


def found_on_pages(question: str, x: str) -> Optional[Dict[str, str]]:
    """Whether FinLit's pages hold something on X, the thing a "doesn't hold" line would name (the coordinator, 28 Dec 2026, #2873 point B):
    a Glossary term or alias that shares one of X's words ("a circuit filter": Circuit limit; "the STT": Trading charges (... STT ...)), or a
    Learn FAQ whose own question holds every one of X's words. A thing of one company's ("the implied volatility of Infosys options") is
    not looked for: the Glossary's general meaning is no answer on it. Returns the page as a link ({"to", "label"}), or None. Pure apart from
    the Glossary and the pack: tested against both."""
    if re.search(r"(?<!^)\b[A-Z][a-z]{2,}", (x or "").strip()):
        return None
    words = _found_words(x)
    if not words:
        return None
    bare = _no_bracket(x)
    stem = lambda w: w.lower().rstrip("s")[:6]                    # noqa: E731
    want = {stem(w) for w in words}
    link = lambda t: {"to": f"/glossary#{t.get('id')}", "label": f"Glossary: {str(t.get('term'))[:48]}"}      # noqa: E731
    try:
        from .cards import glossary_index, term_of
        exact = term_of(bare)
        if exact:
            return link(exact)                                    # "EMI (equated monthly instalment)": the term itself
        entries = list({id(t): t for t in glossary_index().values()}.values())
    except Exception:  # noqa: BLE001  (no Glossary read: nothing found there)
        entries = []
    want = {stem(w) for w in _found_words(bare)} or want
    toks_of = []
    for t in entries:
        names = [str(t.get("term") or "")] + [str(a) for a in (t.get("aliases") or [])]
        toks_of.append((t, {stem(w) for n in names for w in re.findall(r"[A-Za-z][A-Za-z-]{1,30}", n) if len(w) >= 3 or w.isupper()}))
    seen = lambda w: sum(w in k for _t, k in toks_of)               # noqa: E731  how many entries name the word
    order = [stem(w) for w in _found_words(bare)]
    last = order[-1] if order else ""                            # only the head, the last word, may be missing
    for t, toks in toks_of:                                      # an entry naming every word of X, or every word but one when the words
        got = want & toks                                       # it names are rare in the Glossary ("a circuit filter": Circuit limit;
        if len(want) == 1 and got == want and seen(next(iter(want))) > 3 and branch_rules():
            continue                                             # one common word alone ("the limit") names no entry (#2900, Basket)
        if got == want or (len(want) >= 2 and len(got) == len(want) - 1 and last not in got and any(seen(w) <= 3 for w in got)):
            return link(t)                                       # never "the term premium": Grey market premium's "premium")

    faq_want = want if len(want) > 1 or not branch_rules() else (want | {stem(w) for w in _found_words(question)})   # one word alone: its words too
    for title, path, _as_of, q, _a in _pack_faqs():
        held = {stem(w) for w in re.findall(r"[A-Za-z][A-Za-z-]{1,30}", q)}
        if faq_want <= held:
            return {"to": f"{path}#faq", "label": f"FinLit Learn: {title}"}
    return None


def _have_said(question: str, subject_said: bool = False) -> str:
    phrase = asked_subject(question)
    if phrase and _glossary_named(question, phrase):         # FinLit holds a Glossary term's meaning: never "doesn't hold implied volatility"
        from .faqlead import subject_of
        whole = subject_of(" ".join((question or "").split()))
        stems = lambda t: {w.lower()[:5] for w in re.findall(r"[A-Za-z]{3,}", t)} - {"the"}      # noqa: E731
        phrase = whole if whole and stems(whole) > stems(re.sub(r"\([^)]{0,300}\)", "", phrase)) and "," not in whole else ""
    if phrase and re.match(r"[A-Z][a-z]+\b", phrase) and not re.match(r"(?:India|Indian|Nifty|Sensex|Basel|SEBI|RBI)\b", phrase) \
            and not (branch_rules() and re.match(r"[A-Z][a-z]+(?:(?:'s|\u2019s)\b|\s[A-Z])", phrase)):   # a place's own name ("Tamil Nadu's") keeps its capitals
        phrase = phrase[:1].lower() + phrase[1:]                    # a Glossary term is a common noun: "implied volatility (IV)"
    if not phrase and not subject_said and not re.match(r"\s{0,3}what\b", question or "", re.I):
        try:                                                        # "What ...": the old line stands (test_ask_771, test_relevance_gate_own); a ruling is asked
            from .answergeneral import reported_line
            said = reported_line(question)
        except Exception:  # noqa: BLE001
            said = ""
        if said.startswith("FinLit doesn't hold "):
            return said                                             # the asked part, with its subject (M5-Q9: "which ... promoter pledging rise")
    if phrase and not _glossary_named(question, phrase):            # "What is X?" not held: "an explanation of X" (the coordinator, 17:48, point 2)
        from .answergeneral import explanation_line
        return explanation_line(question, HAVE_SUBJECT.format(subject=phrase))
    return HAVE_SUBJECT.format(subject=phrase) if phrase else f"{HAVE_INTRO}."


HAVE_AGAIN = "Ask again in a few minutes for a full written answer, or ask about one company, one figure or one period."
HAVE_NARROW = "Ask about one company, one figure or one period, and FinLit answers from the figures it holds."


def have_text(question: str, named: Sequence[str], written: bool = True,
              nearest: Sequence[Dict[str, str]] = (), opener: Optional[str] = None, gap: Optional[str] = None,
              read_failed: bool = False) -> Tuple[str, List[Dict[str, str]]]:
    """Rung 4, "what FinLit has on this": says plainly that FinLit holds no figure that answers it, why that can be, and the FinLit pages
    with the nearest figures (the companies named, the Learn pages an answer held back by the on-topic guard read (`nearest`, at most 2), the
    pages the question's words point to, Learn). Never empty. Pure: tested."""
    from . import site_pages
    links: List[Dict[str, str]] = []
    for s in list(dict.fromkeys(x.upper() for x in named if x))[:3]:
        links.append({"to": f"/stocks/{s}", "label": f"{s} company report"})
    for x in [y for y in nearest if str(y.get("to") or "").startswith("/learn")][:2]:
        if not any(z["to"] == x["to"] for z in links):
            links.append({"to": str(x["to"]), "label": str(x.get("label") or "FinLit Learn")})
    for p in site_pages.pages_for(question, 3):
        to = site_pages.link_of(p, {})
        if not any(x["to"] == to for x in links):
            links.append({"to": to, "label": p.title})
    if not any(x["to"].startswith("/learn") for x in links):
        links.append({"to": "/learn", "label": "FinLit Learn (sector, industry and economy documents)"})
    kept = not_kept(question)
    said_first = _have_said(question, False)
    named = re.match(r"FinLit doesn't hold (?:an explanation of |an answer on )?(.{2,200}?)\.$", said_first)
    found = found_on_pages(question, named.group(1)) if named else None
    if found and not any(x["to"] == found["to"] for x in links):
        links.insert(0, found)                                    # the page that holds something on it, linked (#2873 point B)
    from . import explain as _explain
    # the coordinator (27 Dec 2026, 16:33, point C): the line naming the asked part is a stronger claim than "doesn't hold an answer", so it is
    # sent only when no read failed and no page found for the question speaks of its subject; else the old sentence, with the page as a link
    try:
        from .asksubject import speaks_of_question as _speaks, subject as _subject
        _subj = _subject(question)
        on_subject = [x for x in links if x["to"].startswith("/stocks/") or (_subj and _speaks(x["label"], question, _subj))]
    except Exception:  # noqa: BLE001
        on_subject = list(links)
    plain = bool(gap) or read_failed or bool(on_subject)
    if _explain.on():   # the coordinator (27 Dec 2026): links only on the question's subject, else none (never amusement parks for a holiday)
        from .asksubject import speaks_of_question, subject
        subj = subject(question)
        links = [x for x in links if x["to"].startswith("/stocks/") or (subj and speaks_of_question(x["label"], question, subj))]
    if opener:          # behind ASK_EXPLAIN (OWN-AI, 24 Dec 2026): the nearest held fact first, then the gap in one short line (ask/nearest)
        from .explain import HEADINGS
        from .nearest import opener_leads
        # the gap names what was asked, as the plain have reply does; the meaning leads only when it is the answer, and otherwise follows the
        # gap as what the term means (the composer's own heading), so the reply stays an honest gap that explains
        said = kept or gap or _have_reply_line(question, plain)
        lines = [opener, said] if opener_leads(question) else [said, "", HEADINGS[0], opener, ""]
        if links:
            lines += ["The nearest figures FinLit has are on these pages:"]
            lines += [f"- {x['label']}: finlitventures.com{x['to']}" for x in links]
        lines.append(HAVE_AGAIN if written else HAVE_NARROW)
        return "\n".join(lines), links
    if _explain.on():   # one sentence on what is not held; "could not read it just now" never stands where no read failed
        lines = [(kept or _have_reply_line(question, plain)) + (" The nearest figures FinLit has are on these pages:" if links else "")]
        lines += [f"- {x['label']}: finlitventures.com{x['to']}" for x in links]
        lines.append(HAVE_AGAIN if written else HAVE_NARROW)
        return "\n".join(lines), links
    lines = [f"{kept} The nearest figures FinLit has are on these pages:" if kept else
             f"{_have_reply_line(question, plain)} It may not be in the filings and data FinLit keeps"
             + (", or FinLit could not read it just now" if read_failed else "")   # only when a read failed (#2873 review, point 5)
             + ". Nothing is guessed. "
             "The nearest figures FinLit has are on these pages:"]
    lines += [f"- {x['label']}: finlitventures.com{x['to']}" for x in links]
    # OWN-AI: "a full written answer in a few minutes" only when one can come (an engine failed for now); with no model (no key, local
    # mode, a plan without written answers) it never would, so the reply does not promise it
    lines.append(HAVE_AGAIN if written else HAVE_NARROW)
    return "\n".join(lines), links


# A central bank, a development bank or a monetary authority is not the Banks industry (AI-CONTENT's #2188, 22 Dec 2026: "where do central banks
# think the neutral rate is" (h2h CBK-10) read the Banks doc): their names are taken out before the industry is looked for, so "the RBI's hike and
# bank margins" still reads the Banks doc.
_CENTRAL_BANK = re.compile(r"\b(?:central\s+banks?|reserve\s+bank(?:\s+of\s+\w+)?|federal\s+reserve|world\s+bank|people'?s\s+bank\s+of\s+china|"
                           r"bank\s+of\s+(?:england|japan|canada|korea|russia|international\s+settlements)|european\s+central\s+bank|"
                           r"(?:asian|african|new)\s+development\s+bank|rbi|fed|fomc|ecb|boj|boe|pboc|mpc|imf)\b", re.I)


# A question about another country's economy is not about an Indian industry (AI-CONTENT's routing check, 22 Dec 2026: "How deep is China's
# property crisis, and how exposed are banks and local governments?" read India's Banks doc ahead of the China doc). "US" counts only in
# capitals ("us" is a word); a question that also names India ("US tariffs on Indian textiles") keeps its industry.
_ABROAD = re.compile(r"\b(?:china|chinese|taiwan(?:ese)?|japan(?:ese)?|korea(?:n)?|hong kong|singapore(?:an)?|united states|america(?:n)?|"
                     r"euro ?(?:area|zone)|europe(?:an)?|germany|german|france|french|britain|british|united kingdom|brazil(?:ian)?|"
                     r"russia(?:n)?|indonesia(?:n)?|vietnam(?:ese)?|australia(?:n)?|canada|canadian|mexico|mexican|saudi|uae|turkey|turkish|"
                     r"argentin\w*|south africa(?:n)?|silicon valley|wall street)\b", re.I)
_ABROAD_CAPS = re.compile(r"\b(?:US|U\.S\.|USA|UK|EU)\b")
_INDIA = re.compile(r"\b(?:india|indian|indians|nse|bse|sensex|nifty|rbi|sebi|₹|rupees?|crore|lakh)\b", re.I)


def abroad_only(question: str) -> bool:
    """True when the question names another country or region and nothing Indian. Pure: tested."""
    q = question or ""
    return bool((_ABROAD.search(q) or _ABROAD_CAPS.search(q)) and not _INDIA.search(q))


def industry_doc(question: str) -> Optional[str]:
    """The address of the one industry's FinLit Learn doc the question names (ownreports' industry words, deep report or not), or None (no
    industry, or two, or no doc published). A central bank's name does not name the Banks industry, and a question about another country
    and nothing Indian names no Indian industry (abroad_only). Pure: tested."""
    from . import ownreports
    from ..learn import tree
    hit = None if abroad_only(question) else ownreports.any_industry_of(_CENTRAL_BANK.sub(" ", question or ""))
    if not hit:
        return None
    d = tree.by_id().get(hit[0])
    if not d or d.get("phase") != 1 or not d.get("slug"):
        return None
    return str(d["slug"])


# OWN-AI (A12b's analysis of ai-h2h-check run 6, #873, 22 Dec 2026): an industry question with no model read 3 pieces of the industry's
# doc, 2 at most from a section, and never its sub-industries' docs, so a figure the docs hold did not reach the answer: steel's five risks
# (M6-22), cement's margins and fuel costs (M6-03), five years of IT margins (M6-09, in the consulting sub-industry's doc), the electric share
# of two-wheelers (M6-17, in the 2/3 Wheelers doc), RBI's 2026 changes and the banks' dates ahead (M6-08, M6-29). Each section of a deep
# report opens with a lead line that states its figure; the question's topic names the section, so its lead is read, from every doc named.
SECTION_TOPICS: Tuple[Tuple[Tuple[str, ...], re.Pattern], ...] = tuple((keys, re.compile(p, re.I)) for keys, p in (
    (("risk",), r"\brisks?\b|\bthreats?\b|\bmost exposed\b"),
    (("policy", "pol"), r"\brules?\b|\bregulat(?:ion|ions|ory|or|ors)\b|\bpolic(?:y|ies)\b|\bcirculars?\b|\bnorms\b|\bguidelines?\b|\bduty\b|"
                        r"\bduties\b|\bschemes?\b|\bgst\b"),
    (("watch", "ind"), r"\bwatch\b|\bdata releases?\b|\bupcoming\b|\bdates?\b|\bcalendar\b|\bnext (?:few|two|three|six|\d+) months\b"),
    (("profit",), r"\bmargins?\b|\bprofitab\w*"),
    (("quarter", "res"), r"\b(?:latest|last|this|recent|previous) quarter\b|\bgrew (?:revenue|sales|profit)\b"),
    (("demand",), r"\bmarket size\b|\bhow big\b|\bdemand\b|\bvolumes?\b|\bexports?\b|\bimports?\b(?! alerts?)|\bsales\b|\belectric\b|"
                  r"\bev share\b|\b(?:deposit|loan|credit) growth\b|\bdeposits? (?:grow|lag)\w*"),
    (("money",), r"\b(?:make|makes|earn|earns) (?:their |its )?money\b|\bbusiness model\b|\bhow do\b[^?]{0,40}\bearn\b"),
    (("peer", "cos"), r"\bmarket shares?\b|\bgained or lost\b|\b(?:which|what) companies\b|\bfastest\b|\bleaders?\b|\blead it\b"),
    (("val",), r"\bvaluations?\b|\bp/?e\b|\bprice[- ]to[- ]\w+"),
    (("bs",), r"\bbalance sheets?\b|\bnpas?\b|\bbad loans\b|\bnet debt\b|\bleverage\b"),
    # OWN-AI (the owner's member run M9, 25 Dec 2026, Q6 "Why have Indian IT stocks moved the way they have over the last three months?"):
    # how an industry's shares moved is told by its doc's "At a glance" lead (Sector Pulse, Sector Rotation) and what drove it, never by one
    # company's row
    (("glance", "drivers"), r"\b(?:stocks?|shares?|sector|industry)\b[^?.]{0,40}\b(?:moved?|moving|fallen|fall|fell|risen|rise|rose|rall(?:y|ied)|"
                            r"slumped|lagged|(?:under|out)perform\w*|performed|performance)\b|\bhow (?:have|has) [^?.]{0,40}\b(?:stocks?|shares?) "
                            r"(?:done|fared)\b"),
))
# a word the lead of any section may carry where no topic names it (exports in Specialty Chemicals' policy section)
_SECTION_WORDS = re.compile(r"\b(?:exports?|imports?(?! alerts?)|electric|capacity|realisation|kiln|fuel)\b", re.I)
# sub-industry docs a question names in other words than their titles
_SUB_WORDS: Tuple[Tuple[str, re.Pattern], ...] = tuple((slug_end, re.compile(p, re.I)) for slug_end, p in (
    ("2-3-wheelers", r"\b(?:two|three|2|3)[- ]?wheelers?\b|\bscooters?\b|\bmotorcycles?\b"),
    ("passenger-cars-utility-vehicles", r"\bpassenger (?:vehicles?|cars?)\b|\butility vehicles?\b|\bsuvs?\b"),
    ("tractors", r"\btractors?\b"),
    ("private-sector-bank", r"\bprivate(?:[- ]sector)? banks?\b"),
    ("public-sector-bank", r"\b(?:public[- ]sector|state[- ]owned|state|psu|government[- ]owned) banks?\b"),
))


# OWN-AI (run 6, the coordinator's B2, 23 Dec 2026): an economy doc the question names, read for its own sections: "What GST rates apply to
# cement, cars and two-wheelers today, and what changed in the last year?" (M6-27) read only the 2/3 Wheelers doc's policy line, while the GST
# doc's "Rates on everyday items" lead names all three ("ACs, TVs, small cars and cement fell to 18%; colas and big cars rose to 40%"). Its
# sections have their own keys, so they are picked for that doc alone (an industry doc's "glance" is a count, not an answer).
# A doc's sections follow what is asked of it: GST rates ("rates", "glance", "changed") or GST collections as a sign of demand ("read"); a
# question that names GST for neither reads nothing from it.
ECONOMY_DOCS: Tuple[Tuple[re.Pattern, str, Tuple[Tuple[re.Pattern, Tuple[str, ...]], ...]], ...] = (
    (re.compile(r"\bgst\b|\bgoods and services tax\b", re.I), "/learn/economy/gst-rates-and-council", (
        (re.compile(r"\brates?\b|\bslabs?\b|\bapply to\b|\bcharged on\b|\btax(?:ed)? on\b", re.I), ("rates", "glance", "changed")),
        # collections only: "what do high-frequency indicators (GST, e-way bills, power) say about demand" (ECO-17) is not answered by how to
        # read the GST figure (B7's dry run, 23 Dec 2026)
        (re.compile(r"\bcollections?\b|\bmop[- ]up\b", re.I), ("read",)),
    )),
    # OWN-AI (the coordinator's C2, 27 Dec 2026, B7's reach list): "How are equity and debt mutual funds taxed now?" (MFD-23) read fund flows
    # and fund categories, while the income-tax doc's "What it covers" says it ("gains on listed shares and equity mutual funds are taxed at
    # flat rates set by how long they were held; gains on debt funds bought on or after 1 April 2023 ... at slab rates") and its "Tax on
    # investment gains" gives the rates. Only tax on what that doc covers: mutual funds, shares and their gains, the slabs and the regimes;
    # never GST, a REIT's or a bond's distributions, a company's tax, shares held abroad (taxed otherwise; reported in Schedule FA), the
    # grandfathering of old gains, or a comparison with PMS or AIFs: the doc's rates would answer those wrongly or in part (the 623, 27 Dec 2026).
    (re.compile(r"\b(?:tax(?:ed|es|ation)?|ltcg|stcg)\b", re.I), "/learn/economy/income-tax-and-capital-gains", (
        (re.compile(r"^(?!.*\b(?:gst|reits?|invits?|bonds?|nri|dividend distribution|corporate tax|us|u\.s(?=\.)|american|foreign|overseas|abroad|international|global|schedule fa|lrs|grandfather\w*|pms|aifs?|compare\w*|versus|vs)\b).*\b(?:(?:equity|debt|hybrid|mutual|index)"
                    r" funds?|mutual funds?|shares?|stocks?|capital gains?|ltcg|stcg)\b", re.I | re.S), ("what", "cg")),
        (re.compile(r"^(?!.*\b(?:gst|reits?|invits?|bonds?|nri|corporate tax|us|u\.s(?=\.)|foreign|overseas|abroad|schedule fa)\b).*\b(?:income[- ]tax|tax slabs?|slab rates?|tax regimes?|"
                    r"(?:old|new) regime|rebate)\b", re.I | re.S), ("glance", "slabs")),
    )),
)


_BRANCH_DOCS = frozenset({"/learn/economy/income-tax-and-capital-gains"})


def economy_docs(question: str) -> List[Tuple[str, Tuple[str, ...]]]:
    """The economy docs the question names, each with the section keys read from it for what it asks. Pure: tested."""
    q = question or ""
    out: List[Tuple[str, Tuple[str, ...]]] = []
    for rx, slug, asks in ECONOMY_DOCS:
        if slug in _BRANCH_DOCS and not main_rules():
            continue                                   # a doc this branch added to the reach list: with the switch on only
        if rx.search(q):
            keys = next((k for ask, k in asks if ask.search(q)), None)
            if keys:
                out.append((slug, keys))
    return out


def section_topics(question: str) -> List[str]:
    """The Learn section keys the question's topic names, in the order of the topics (empty: none). Pure: tested."""
    out: List[str] = []
    if branch_rules() and _DEPENDS_ASKED.search(question or ""):
        out.append("drivers")                     # "What does the auto sector depend on?": the page's drivers, not what it covers (#2923)
    for keys, rx in SECTION_TOPICS:
        if rx.search(question or ""):
            out += [k for k in keys if k not in out]
    return out


_DEPENDS_PLAIN = re.compile(r"^what (?:does|do) (?:the |india(?:'s|\u2019s) )?([a-z][a-z &-]{1,40}?) (sector|industry|companies|stocks) "
                            r"(?:mainly |mostly )?depends? on\??$", re.I)


def depends_plain(question: str) -> str:
    """"What does the auto sector depend on?" is "What drives the auto sector?": its page's drivers (the coordinator, 29 Dec 2026, 16:51 IST,
    4). Any other question as it is. Pure: tested."""
    m = _DEPENDS_PLAIN.match(" ".join(str(question or "").split()))
    return f"What drives the {m.group(1)} {m.group(2)}?" if m else question


_DEPENDS_ASKED = re.compile(r"\bdepends? on\b|\bdriv(?:e|es|ers?)\b|\bwhat (?:moves|affects|influences|shapes)\b", re.I)


def _name_words(name: str) -> List[str]:
    return [w.rstrip("s") for w in re.findall(r"[a-z]{3,}", (name or "").lower()) if w not in {"and", "other", "the", "products"}]


_SPAN = re.compile(r"\b(?:two|three|four|five|ten|several|\d{1,2}) years\b|\bover the years\b|\byear by year\b|\bfy ?\d{2}\b", re.I)


def sub_docs(question: str, industry: Optional[str]) -> List[str]:
    """The addresses of the Learn docs whose section leads answer an industry question: the sub-industries the question names (by their title's
    words or their plain names; one whose title the industry named already holds is that industry), then the industry named, then, for a span
    of years (the yearly series are in the sub-industries' reports, M6-09), its sub-industries when it has three or fewer. SECTION_DOCS at most.
    Pure: tested."""
    from ..learn import tree
    q = " ".join((question or "").lower().split())
    words = {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", q)}
    parent = next((d for d in tree.phase1() if industry and d.get("slug") == industry), None)
    held = set(_name_words(str((parent or {}).get("name") or "")))
    named: List[str] = []
    for d in tree.phase1():
        if d.get("level") != "sub" or not d.get("slug") or d.get("canonical"):
            continue
        slug = str(d["slug"])
        nw = _name_words(str(d.get("name") or ""))
        if nw and set(nw) <= held:
            continue                                     # "Fertilizers" inside "Fertilizers & Agrochemicals": the industry's doc is read
        if (nw and all(w in words for w in nw)) or any(slug.endswith("/" + end) and rx.search(q) for end, rx in _SUB_WORDS):
            named.append(slug)
    out = list(dict.fromkeys(named))
    if industry:
        out.append(industry)
        if not named and parent and _SPAN.search(q):
            kids = [str(k["slug"]) for k in tree.phase1() if k.get("parent_id") == parent.get("doc_id") and k.get("slug") and not k.get("canonical")]
            if len(kids) <= 3:
                out += kids
    return list(dict.fromkeys(out))[:SECTION_DOCS]


LOCKED_NOTE = " (this is the section's opening line; the full section opens on a paid plan)"
MONTHLY_NOTE = " (a monthly figure; the question asks about a quarter)"
_ASKS_QUARTER = re.compile(r"\bquarters?\b|\bq[1-4]\b", re.I)
_A_MONTH = re.compile(r"\b(?:in|for) (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b")
_A_QUARTER = re.compile(r"\b(?:Jan|Apr|Jul|Oct)\w*\s*[–-]\s*(?:Mar|Jun|Sep|Dec)\w* \d{4}\b|\bQ[1-4]\b")


def monthly(lead: str, question: str) -> bool:
    """A lead whose figure is one month's (\"registered in November 2026\") given for a question about a quarter (the coordinator, #873 M6-16:
    monthly data must say it is monthly). Pure: tested."""
    return bool(_ASKS_QUARTER.search(question or "") and _A_MONTH.search(lead) and not _A_QUARTER.search(lead))


def subject_first(lead: str, doc: Any, section: Any) -> str:
    """A section's lead opening with its subject, in the cited section's own words ("Power, demand and market size: Power use rose ..."), so a
    reader (and the answer check, B7's dry run of 23 Dec 2026) sees what it is about before the figure; nothing new is said. A lead that
    already opens with that label is left as it is. Pure: tested."""
    d, sec = " ".join(str(doc or "").split()), " ".join(str(section or "").split())
    if sec and not sec[:2].isupper():
        sec = sec[0].lower() + sec[1:]
    label = f"{d}, {sec}" if sec else d
    if not d or lead.lower().startswith(label.lower()):
        return lead
    return f"{label}: {lead}"


def section_pieces(reads: Sequence[Dict[str, Any]], topics: Sequence[str], question: str = "") -> List[Dict[str, Any]]:
    """The leads of the sections the question's topic names (and of any section whose lead carries one of its words: exports, electric, ...)
    from FinLit AI's read of each doc (/api/learn/ai), as Learn pieces, SECTION_LINES at most. A section this member's plan does not open
    gives the line the page shows every plan, said so (the launch point: never a bare gap, never more than the page shows). Pure: tested."""
    asked = {m.group(0).lower().rstrip("s") for m in _SECTION_WORDS.finditer(question or "")}
    out: List[Dict[str, Any]] = []
    seen: set = set()
    for doc in reads:
        if not isinstance(doc, dict) or not doc.get("found"):
            continue
        secs = [s for s in doc.get("sections") or [] if isinstance(s, dict) and str(s.get("answer_line") or "").strip()]
        by_key = {str(s.get("key")): s for s in secs}
        picked = [by_key[k] for k in topics if k in by_key]
        by_topic = len(picked)
        picked += [s for s in secs if s not in picked and asked and any(w in str(s["answer_line"]).lower() for w in asked)]
        for i, s in enumerate(picked):
            lead = " ".join(html.unescape(str(s["answer_line"])).split())
            if lead in seen:
                continue
            seen.add(lead)
            day = _day(doc.get("as_of"))
            note = (MONTHLY_NOTE if monthly(lead, question) else "") + (LOCKED_NOTE if s.get("not_read") else "")
            out.append({"text": subject_first(lead, doc.get("doc"), s.get("section")) + note, "doc": doc.get("doc"), "heading": s.get("section"),
                        "cite": f"FinLit Learn: {doc.get('doc')} › {s.get('section')}" + (f" · {day}" if day else ""), "link": s.get("link"),
                        **({"by_word": True} if i >= by_topic else {})})
            if len(out) >= SECTION_LINES:
                return out
    return out


# OWN-AI (the coordinator's go, 23 Dec 2026; #873): the Industry KPI registry (task #763/#887: each company's KPIs from its filings, each value
# with its filing, date and page) answers "which private banks have the highest CASA ratio" exactly, once filled. With no model it was never
# read. When the question names a registry measure and companies or one industry with a registry table, the figures come first, cited.
KPI_ASK: Tuple[Tuple[str, re.Pattern], ...] = tuple((key, re.compile(p, re.I)) for key, p in (
    ("casa", r"\bcasa\b|\bcurrent (?:and|&) savings"),
    ("nim", r"\bnims?\b|\bnet interest margins?\b"),
    ("gnpa", r"\bgross npas?\b|\bgnpa\b|\bgross non[- ]performing"),
    ("nnpa", r"\bnet npas?\b|\bnnpa\b|\bnet non[- ]performing"),
    ("pcr", r"\bprovision(?:ing)? coverage\b|\bpcr\b"),
    ("credit_cost", r"\bcredit costs?\b"),
    ("car", r"\bcapital adequacy\b|\bcrar\b"),
    ("cet1", r"\bcet\s*1\b|\bcommon equity tier\b"),
    ("realisation", r"\breali[sz]ations?\b"),
    ("ebitda_per_tonne", r"\bebitda per tonne\b"),
    ("steel_ebitda_t", r"\bebitda per tonne\b"),
    ("cc_growth", r"\bconstant currency\b"),
    ("deal_wins", r"\bdeal wins?\b|\btcv\b|\btotal contract value\b"),
    ("attrition", r"\battrition\b"),
    ("headcount", r"\bheadcount\b"),
    ("anda_filed", r"\bandas?\b"),
    ("anda_pending", r"\bandas?\b"),
    ("rnd_pct", r"\br&d\b|\bresearch and development\b"),
    ("us_revenue", r"\bus (?:revenue|sales|generics)\b"),
    ("ev_share", r"\belectric vehicles?\b|\bev share\b|\bev penetration\b"),
    ("plf", r"\bplant load factor\b|\bplf\b"),
    ("arpu", r"\barpu\b|\baverage revenue per user\b"),
    ("churn", r"\bchurn\b"),
    ("order_book", r"\border books?\b"),
    ("order_inflow", r"\border inflows?\b"),
    ("presales", r"\bpre[- ]?sales\b|\bbookings\b"),
    ("occupancy", r"\boccupancy\b"),
    ("revpar", r"\brevpar\b"),
    ("ssg", r"\bsame[- ]store\b"),
    ("load_factor", r"\bload factor\b"),
    ("export_share", r"\bexport share\b|\bdepend\w* (?:most )?on exports\b"),
))
KPI_TOP = 10                     # companies in a ranking from the registry's industry table
KPI_SERIES = 3                   # of them, read for their periods when the question asks how a measure changed
_KPI_TREND = re.compile(r"\bchang\w*\b|\btrend\b|\bover the (?:last|past)\b|\bmoved\b|\bgrew\b|\bfell\b|\brose\b", re.I)
_KPI_LOW = re.compile(r"\blowest\b|\bsmallest\b|\bleast\b|\bweakest\b", re.I)
_PERIODS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_PERIODS_ASKED = re.compile(r"\b(?:last|past) (two|three|four|five|six|[2-6]) (?:quarters|years|periods)\b", re.I)


def kpi_measures(question: str) -> List[str]:
    """The registry measures the question names, in the registry's order. Pure: tested."""
    return [k for k, rx in KPI_ASK if rx.search(question or "")]


def kpi_periods(question: str) -> int:
    """How many periods of each measure to give: those asked ("the last four quarters"), else 4 when it asks how it changed, else 1. Pure."""
    m = _PERIODS_ASKED.search(question or "")
    if m:
        w = m.group(1).lower()
        return int(w) if w.isdigit() else _PERIODS[w]
    return 4 if _KPI_TREND.search(question or "") else 1


def doc_symbols(slug: str) -> List[str]:
    """The listed companies a packaged Learn report links to (its /stocks/<symbol> links): a sub-industry's members ("private banks"). Pure
    over the packaged reports."""
    from pathlib import Path
    from ..learn import tree
    d = next((x for x in tree.phase1() if x.get("slug") == slug), None)
    f = Path(__file__).resolve().parents[1] / "learn" / "data" / "deep" / f"{(d or {}).get('doc_id')}.json"
    try:
        text = html.unescape(f.read_text(encoding="utf-8").replace("\\u0026", "&"))      # "J&amp;KBANK" is J&KBANK
        return sorted(set(re.findall(r"/stocks/([A-Z][A-Z0-9&-]{1,19})(?![A-Za-z0-9&-])", text)))
    except OSError:
        return []


def _kpi_value(v: Dict[str, Any]) -> str:
    from . import kpis
    try:
        return kpis.said(v)
    except Exception:
        return ""


def kpi_company_lines(body: Dict[str, Any], keys: Sequence[str], periods: int) -> List[str]:
    """One line per measure asked for a company: its latest `periods` values, each with its filing, date and page. Pure: tested."""
    sym = str(body.get("symbol") or "").upper()
    out: List[str] = []
    for m in body.get("measures") or []:
        if not isinstance(m, dict) or m.get("measure") not in keys:
            continue
        vals = [x for x in (_kpi_value(v) for v in (m.get("values") or [])[:periods]) if x]
        if vals:
            out.append(f"- {sym}, {m.get('label')}: " + "; ".join(vals) + f" (FinLit's KPI registry, finlitventures.com/stocks/{sym})")
    return out


def kpi_ranking_lines(body: Dict[str, Any], key: str, low: bool = False, only: Sequence[str] = ()) -> Tuple[List[str], List[str]]:
    """The registry's industry table ranked by one measure (highest first, or lowest), KPI_TOP at most, among `only` when given; each value with
    its period, filing and page; a company whose latest period is older than most is said so. Returns (lines, symbols ranked). Pure: tested."""
    rows = []
    for c in body.get("companies") or []:
        v = ((c or {}).get("values") or {}).get(key) if isinstance(c, dict) else None
        if isinstance(v, dict) and isinstance(v.get("value"), (int, float)) and (not only or c.get("symbol") in only):
            rows.append((str(c.get("symbol")), v))
    if not rows:
        return [], []
    rows.sort(key=lambda r: r[1]["value"], reverse=not low)
    rows = rows[:KPI_TOP]
    common = max(set(v.get("period") for _, v in rows), key=lambda p: sum(1 for _, v in rows if v.get("period") == p))
    label = next((m.get("label") for m in body.get("measures") or [] if isinstance(m, dict) and m.get("measure") == key), key)
    out = [f"- {i}. {sym}, {label}: {_kpi_value(v)}" + (f" (an earlier period than {common})" if v.get("period") != common else "")
           + f" (FinLit's KPI registry, finlitventures.com/stocks/{sym})" for i, (sym, v) in enumerate(rows, 1)]
    return out, [s for s, _ in rows]


async def kpi_reads(gw: Any, question: str, named: Sequence[str], industry: Optional[str]) -> Optional[Dict[str, Any]]:
    """The registry's figures for the measures the question names: the companies named (their tables), or the industry named (its table,
    ranked; for a question about change, the periods of the first KPI_SERIES), or None when nothing is asked or held. Signed-in members only,
    the same for every plan (the routes' own rule)."""
    from . import kpis
    keys = kpi_measures(question)
    if not keys or not hasattr(gw, "json"):
        return None
    periods = kpi_periods(question)
    lines: List[str] = []
    syms = list(dict.fromkeys(x.upper() for x in named if x))[:CARD_READS]
    ranked: List[str] = []
    if not syms and industry:
        from ..learn import tree
        doc = next((d for d in tree.phase1() if d.get("slug") == industry), None)
        key = kpis.INDUSTRY.get(str((doc or {}).get("name") or ""))
        if not key:
            return None
        body = await gw.json(f"/api/kpis/industry/{key}", {})
        held = {m.get("measure") for m in (body or {}).get("measures") or [] if isinstance(m, dict)}
        subs = [d for d in sub_docs(question, industry) if d != industry]
        only = sorted({s for d in subs for s in doc_symbols(d)})
        for k in [k for k in keys if k in held]:
            got, order = kpi_ranking_lines(body or {}, k, bool(_KPI_LOW.search(question)), only)
            if got:
                scope = f" among {', '.join(str(next((d.get('name') for d in tree.phase1() if d.get('slug') == x), x)) for x in subs)}" if only else ""
                lines += [f"Ranked by {next(m.get('label') for m in body['measures'] if m.get('measure') == k)}{scope}, latest period each:"] + got
                ranked += [s for s in order if s not in ranked]
        if periods > 1:
            syms = ranked[:KPI_SERIES]
    if syms:
        got = await asyncio.gather(*(gw.json(f"/api/kpis/company/{s}", {}) for s in syms), return_exceptions=True)
        for body in got:
            if isinstance(body, dict):
                lines += kpi_company_lines(body, keys, periods)
    return {"lines": lines} if lines else None


# OWN-AI (run 6 of the answer check, 23 Dec 2026): "Which Nifty 50 stocks saw FPI ownership fall by more than 1 percentage point between June
# and September 2026?" (T2), "How did FII ownership change in each Nifty IT stock ...?" (T4), "Which Nifty 500 companies saw promoter pledging
# rise by more than 5 percentage points in the latest quarter?" (Q9): FinLit's shareholding screen (task #561, GET /api/ownership/screen) answers
# each exactly from the filings it stores, but only the model's screen_shareholding tool read it; with no model the member got "not held".
# When the question names an index FinLit keeps, a holder and an ownership change, the screen is read with the question's own conditions and
# quarters, and its figures come first with the screen's source, date, what it could not check and why.
OWNER_HOLDERS: Tuple[Tuple[str, re.Pattern], ...] = tuple((h, re.compile(p, re.I)) for h, p in (
    ("pledge", r"\bpledg\w*"),
    ("lock_in", r"\block[- ]?ins?\b"),
    ("promoter", r"\bpromoters?\b(?!'?s? pledg| pledg)"),
    ("fii", r"\bf[ip]is?\b|\bforeign (?:institution\w*|investors?|portfolio investors?|funds?)\b"),
    ("dii", r"\bdiis?\b|\bdomestic institution\w*"),
    ("mf", r"\bmutual funds?\b|\bmfs?\b"),
    ("public", r"\bretail (?:investors?|holding|ownership|shareholders?|shareholding)\b|\bpublic shareholding\b"),
    ("government", r"\bgovernment(?:'s)? (?:holding|stake|ownership|shareholding)\b"),
))
_OWNERSHIP = re.compile(r"\bownership\b|\bhold(?:ing|ings)?\b|\bstakes?\b|\bpledg|\bshareholding\b|\block[- ]?in", re.I)
_OWNER_MOVE = re.compile(r"\b(?P<verb>rise|rises|rose|risen|rising|increase[ds]?|increasing|gain(?:ed|s)?|up|raised?|fall|falls|fell|fallen|falling|"
                         r"drop(?:ped|s)?|decline[ds]?|declining|cut|down|decrease[ds]?|reduced?)\b[^.?;\d]{0,60}"
                         r"(?P<n>\d{1,3}(?:\.\d{1,2})?) ?(?:percentage points?|pp|pts?|points?|%)", re.I)
# CodeQL (23 Dec 2026): one bounded gap holding no digit, so "by", "more than" and the spaces need no pattern of their own and the gap and the
# number can never trade characters; a question is scanned to OWNER_SCAN characters at most
OWNER_SCAN = 600
_UP = re.compile(r"^(?:rise|rises|rose|risen|rising|increase[ds]?|increasing|gain(?:ed|s)?|up|raised?)$", re.I)
_SPAN_Q = re.compile(r"\b(?:between|from) {1,3}([A-Za-z]{3,9})\.?(?: {1,3}(\d{4}))? {1,3}(?:and|to) {1,3}([A-Za-z]{3,9})\.? {1,3}(\d{4})\b", re.I)
OWNER_SHOWN = 15


def _index_names() -> List[Tuple[re.Pattern, str]]:
    """Each index FinLit keeps as a pattern of its label's words (longest first), with a few common names."""
    from ..screener.catalog import INDEX_LISTS
    names = [(label, code) for code, (label, _) in INDEX_LISTS.items()]
    names += [("Bank Nifty", "NIFTYBANK"), ("Nifty Financial Services", "NIFTYFINSERVICE"), ("Nifty Fifty", "NIFTY50"),
              ("Nifty Information Technology", "NIFTYIT"), ("Nifty PSU Banks", "NIFTYPSUBANK")]
    names.sort(key=lambda x: -len(x[0]))
    return [(re.compile(r"\b" + r"\s*".join(re.escape(w) for w in label.split()) + r"\b", re.I), code) for label, code in names]


def ownership_ask(question: str) -> Optional[Dict[str, str]]:
    """The shareholding screen's parameters a question asks (index, from, to, where, show), or None when it does not name an index FinLit keeps,
    a holder and an ownership change. Pure: tested."""
    from ..holdings_screen import quarter_key
    q = " ".join((question or "")[:OWNER_SCAN].split())   # bounded, and any run of spaces, tabs or newlines read as one space
    if not _OWNERSHIP.search(q):
        return None
    index = next((code for rx, code in _index_names() if rx.search(q)), None)
    found = [(m.start(), h) for h, rx in OWNER_HOLDERS for m in rx.finditer(q)]
    if not index or not found:
        return None
    found.sort()
    where: List[str] = []
    for m in _OWNER_MOVE.finditer(q):
        before = [h for at, h in found if at < m.start()]
        if before:
            n = float(m.group("n"))
            where.append(f"{before[-1]}>{n:g}" if _UP.match(m.group("verb")) else f"{before[-1]}<-{n:g}")
    # mutual funds alone are not stored: the screen says so for a condition on them and shows the DII total (which holds them) in their place
    shown = [("dii" if h == "mf" else h) for _, h in found]
    out = {"index": index, "show": ",".join(dict.fromkeys(shown)), "where": ",".join(dict.fromkeys(where))}
    span = _SPAN_Q.search(q)
    if span:
        a, b = f"{span.group(1)[:3]} {span.group(2) or span.group(4)}", f"{span.group(3)[:3]} {span.group(4)}"
        if quarter_key(a) and quarter_key(b):
            out.update({"from": a, "to": b})
    return out


def _pts(x: float) -> str:
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):.2f} pts"


def ownership_lines(d: Dict[str, Any]) -> List[str]:
    """The screen's answer as lines: what was compared, the companies that met the conditions with each holder's two quarters and the change,
    what was not applied and why, the move across the index, what could not be checked and why, then the source and date. Pure: tested."""
    idx, quarters = d.get("index") or {}, d.get("quarters") or {}
    cols = d.get("columns") or {}
    short = {h: {"Foreign institutions": "FII/FPI", "Domestic institutions": "DII"}.get(str(v).split(" (")[0], str(v).split(" (")[0]) for h, v in cols.items()}
    out = [f"FinLit's shareholding screen of the {idx.get('name')} ({idx.get('members')} companies as listed today), {quarters.get('compared')}:",
           "- Conditions: " + "; ".join(str(c) for c in d.get("conditions") or []) + "."]
    matches = d.get("matches") or []
    every = str((d.get("conditions") or [""])[0]).startswith("none:") and branch_rules()
    if every:                                   # M5-T4 (the coordinator, 28 Dec 2026, point 6): no condition asked, so none is said; the finding leads
        out.pop()
        for h, b in (d.get("acrossTheIndex") or {}).items():
            if not (isinstance(b, dict) and b.get("companies")):
                continue
            med = b.get("medianChangePts")
            top = next((m for m in matches if isinstance(m.get(h), list) and len(m[h]) == 3), None)
            who = {"FII/FPI": "Foreign investors'", "DII": "Domestic institutions'"}.get(short.get(h, h), f"{short.get(h, h)}'s")
            name = re.sub(r"^NIFTY\b", "Nifty", str(idx.get("name") or "index"))
            part = (f" (the index has {idx['members']})" if isinstance(idx.get("members"), int) and b.get("companies") != idx["members"] else "")
            out.append(f"- {who} holding rose at {b.get('rose')}, fell at {b.get('fell')} and didn't change at {b.get('unchanged')} of the "
                       f"{b.get('companies')} {name} companies FinLit has figures for{part}"
                       + (f"; the median change was {_pts(float(med))}" if isinstance(med, (int, float)) else "")
                       + (f"; the largest move was {top.get('name') or top.get('symbol')}'s, {top[h][0]:.2f}% → {top[h][1]:.2f}% "
                          f"({_pts(top[h][2])})" if top else "") + ".")
    if not matches:
        out.append(f"- No company met them ({d.get('checked')} checked).")
    for m in matches[:OWNER_SHOWN]:
        figs = []
        for h in cols:
            v = m.get(h)
            figs.append(f"{short[h]} {v[0]:.2f}% → {v[1]:.2f}% ({_pts(v[2])})" if isinstance(v, list) and len(v) == 3
                        else f"{short[h]}: {v}")
        out.append(f"- {m.get('name') or m.get('symbol')} ({m.get('symbol')}): " + "; ".join(figs) + f" (finlitventures.com/stocks/{m.get('symbol')})")
    more = int(d.get("matched") or 0) - min(len(matches), OWNER_SHOWN)
    if more > 0:
        out.append(f"- … and {more} more companies met them.")
    for n in d.get("notApplied") or []:
        out.append(f"- Not applied: {n.get('condition')}. {n.get('why')}")
    for h, b in ({} if every else d.get("acrossTheIndex") or {}).items():
        if isinstance(b, dict) and b.get("companies"):
            med = b.get("medianChangePts")
            out.append(f"- Across the index, {short.get(h, h)}: rose at {b.get('rose')}, fell at {b.get('fell')}, unchanged at {b.get('unchanged')} of "
                       f"{b.get('companies')} companies" + (f"; median change {_pts(float(med))}" if isinstance(med, (int, float)) else "") + ".")
    for n in (d.get("noData") or [])[:3]:
        syms = ", ".join(n.get("symbols") or [])
        out.append(f"- Not checked: {n.get('count')} ({n.get('reason')})" + (f": {syms}" + (" …" if n.get("notNamed") else "") if syms else "") + ".")
    notes = [str(x) for x in d.get("notes") or [] if "today's list" in str(x) or "not investment advice" in str(x)]
    out.append(f"Source: {d.get('source')}; {d.get('asOf')}." + (" " + " ".join(notes) if notes else ""))
    return out


# OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B1): "Which NSE sectors shifted from weak to broad-based strength during
# November 2026? Was the move FII- or DII-led?" (T1) and "Which sectors moved into confirmed strength on Sector Pulse in the last week, and on
# what date did each change?" (N3) are answered by FinLit's Sector Pulse history with NSDL's fortnightly FPI flows by sector (task #562,
# ask/sector_turns.get_sector_history), but only the model's tool read them; with no model the member got "not held". When the question asks
# which sectors turned, shifted or moved into strength, that tool's own reading is rendered: each shift with its first day, whether it came
# from weak, the sector's FPI flow for the fortnight, the market-wide FII and DII figures, and plainly that DII flows by sector are not published.
_TURN_SUBJECT = re.compile(r"\bsectors?\b|\bindustr(?:y|ies)\b|\bsector pulse\b", re.I)
_TURN_MOVE = re.compile(r"\bshift(?:ed|s|ing)?\b|\bturn(?:ed|s|ing)?\b|\bmov(?:ed|e|es|ing) into\b|\bbroad[- ]based strength\b|\bconfirmed strength\b|"
                        r"\brising together\b|\bbounc(?:ed|ing) back\b|\binto strength\b|\bthrust\b", re.I)
_TURN_CONFIRMED = re.compile(r"\bconfirmed\b|\brising together\b", re.I)
_TURN_MONTH = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{4})\b", re.I)
_TURN_WEEKS = re.compile(r"\b(?:last|past)\s+(?:(\d+|two|three|four|six|eight)\s+)?weeks?\b", re.I)
TURNS_SHOWN = 12


def turns_ask(question: str, today: Optional[Any] = None) -> Optional[Dict[str, str]]:
    """The Sector Pulse history read a question asks (month, or start for "the last week"/"the last N weeks"; industries when it asks about
    industries alone; confirmed: only moves into Confirmed), or None when it does not ask which sectors turned. Pure: tested."""
    from datetime import date as _d, timedelta as _td
    q = question or ""
    if not (_TURN_SUBJECT.search(q) and _TURN_MOVE.search(q)):
        return None
    # the market's breadth reading only: "which sectors ..." or Sector Pulse named, never a business turning ("turned profitable")
    if not re.search(r"\bwhich (?:nse |indian )?(?:sectors|industries)\b|\bsector pulse\b|\bstrength\b|\bweak\b", q, re.I) or \
            re.search(r"\bprofit\w*|\bloss(?:es)?\b|\bmargins?\b|\brevenue\b|\bdebt\b|\bearnings\b", q, re.I):
        return None
    out: Dict[str, str] = {}
    if re.search(r"\bindustr", q, re.I) and not re.search(r"\bsectors?\b", q, re.I):
        out["show"] = "industries"
    m = _TURN_MONTH.search(q)
    w = _TURN_WEEKS.search(q)
    if m:
        out["month"] = f"{m.group(2)}-{('jan feb mar apr may jun jul aug sep oct nov dec'.split().index(m.group(1).lower()[:3]) + 1):02d}"
    elif w:
        n = w.group(1) or "1"
        n = int(n) if n.isdigit() else {"two": 2, "three": 3, "four": 4, "six": 6, "eight": 8}[n.lower()]
        day = today or _d.today()
        out["start"] = (day - _td(days=7 * n)).isoformat()
    if _TURN_CONFIRMED.search(q):
        out["confirmed"] = "yes"
    return out


def _cr(v: Any) -> str:
    return (f"₹{v:,.0f} Cr" if v >= 0 else f"−₹{abs(v):,.0f} Cr") if isinstance(v, (int, float)) else "not stated"


def turns_lines(out: Any, confirmed: bool = False) -> List[str]:
    """get_sector_history's reading as lines: the window, each shift into broad strength (or into Confirmed alone) with its first day, from weak
    or not, the state at the window's end and the sector's FPI flow for that fortnight, the market-wide FII and DII figures, the DII gap, then
    the source and date. [] when the history could not be read. Pure: tested."""
    d = getattr(out, "data", None) or {}
    if not d.get("window"):
        return []
    from datetime import date as _d
    fmt = lambda x: f"{_d.fromisoformat(x).day} {_d.fromisoformat(x):%b %Y}"    # noqa: E731
    shifts = [s for s in d.get("shiftsIntoBroadStrength") or [] if not confirmed or s.get("to") == "Confirmed" or s.get("stateAtWindowEnd") == "Confirmed"]
    what = "into Confirmed (most stocks trending up together)" if confirmed else "into broad-based strength"
    lines = [f"FinLit's Sector Pulse history, {d['window']['label']} (week closes: {', '.join(d.get('weekCloses') or [])}): {d.get('show')} that moved {what}:"]
    if not shifts:
        lines.append(f"- None of the {d.get('show')} moved {what} in this window.")
    for s in sorted(shifts, key=lambda x: (x.get("firstDay") or "", x.get("group") or ""))[:TURNS_SHOWN]:
        line = f"- {s.get('group')}: {s.get('from')} to {s.get('to')} on {fmt(s['firstDay'])}"
        if s.get("fromWeak"):
            line += f", from weak (last Washout or Fading reading {fmt(s['lastWeakDay'])})" if s.get("lastWeakDay") else ", from weak"
        if s.get("stateAtWindowEnd") and s.get("stateAtWindowEnd") != s.get("to"):
            line += f"; {s['stateAtWindowEnd']} at the window's end"
        cell = s.get("turnFortnightFpi") or {}
        if cell.get("status") == "ok":
            pct = cell.get("netAsPctOfFpiHoldings")
            line += (f"; FPIs' net investment in the sector, NSDL {cell.get('fortnight')}: {_cr(cell.get('fpiEquityNetCr'))}"
                     + (f" ({pct}% of their holdings)" if pct is not None else "") + (", so FII-led" if (cell.get("fpiEquityNetCr") or 0) > 0 else ""))
        elif cell:
            line += f"; FPI flow for {cell.get('fortnight')}: {cell.get('reason')}"
            before = s.get("fortnightBeforeFpi") or {}
            if before.get("status") == "ok":
                line += f" (the fortnight before, {before.get('fortnight')}: {_cr(before.get('fpiEquityNetCr'))})"
        lines.append(line + ".")
    if len(shifts) > TURNS_SHOWN:
        lines.append(f"- … and {len(shifts) - TURNS_SHOWN} more.")
    if d.get("weakToBroadStrength") and not confirmed:
        lines.append("- From weak to broad strength: " + ", ".join(d["weakToBroadStrength"]) + ".")
    mk = d.get("marketWideByFortnight")
    if isinstance(mk, dict) and mk and "status" not in mk:
        for label, v in mk.items():
            if isinstance(v, dict) and v.get("sessions"):
                lines.append(f"- Market-wide, {label} ({v.get('sessions')} sessions): FIIs net {_cr(v.get('fiiNetCr'))}, DIIs net {_cr(v.get('diiNetCr'))}"
                             + (f" ({v['basis']})" if v.get("basis") else "") + ".")
    lines.append("- DII flows by sector are not published by any source, so no move is called DII-led by sector; a move is called FII-led only "
                 "where FPIs were net buyers of that sector in that fortnight.")
    for w in d.get("weeksWithNoSession") or []:
        lines.append(f"- No reading for the {w.get('week')}: {w.get('reason')}.")
    notes = [str(n) for n in getattr(out, "notes", []) or [] if "six months" in str(n) or "latest session" in str(n) or "could not be read" in str(n)]
    lines.append(f"Source: {getattr(out, 'source', '')}; history as of {d.get('historyDate')}." + (" " + " ".join(notes) if notes else "")
                 + " Describes what the data shows; not a recommendation.")
    return lines


# OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B4): "What is Reliance Industries' 5-year EPS CAGR from FY21 to FY26,
# adjusted for the October 2024 1:1 bonus issue?" (Q5) and "Compute ITC's EPS growth from FY24 to FY26 ... Show the working." (S4) got "holds
# nothing on EPS growth" with no model, while FinLit's financials hold every year's EPS: the company's own reported figure adjusted for each
# later bonus and split where held, else the provider's, already on today's share count (task #896, ask/growth.py). The growth rate is worked
# out here, with its working, from those figures alone: (last / first)^(1 / years) - 1, never adjusted again for a bonus.
_GROWTH_ASK = re.compile(r"\bcagr\b|\bcompound(?:ed)? (?:annual )?growth\b|\bgrowth\b|\bgrows?\b|\bgrew\b|\bgrown\b|\bgrowing\b", re.I)
_LIKE_FOR_LIKE = re.compile(r"\bexcluding\b|\bex[- ](?!dividend)\w+|\blike[- ]for[- ]like\b|\bwithout the\b", re.I)
GROWTH_READS = 3


def growth_ask(question: str) -> Optional[Tuple[str, int, int]]:
    """(metric, first FY, last FY) when the question asks a growth rate of EPS, revenue or net profit between two named fiscal years; else
    None. Pure: tested."""
    from . import growth
    q = question or ""
    if not _GROWTH_ASK.search(q):
        return None
    metric = growth._metric(q)
    years = sorted(set(growth._years(q)))
    if not metric or len(years) < 2:
        return None
    return metric, years[0], years[-1]


def growth_lines(sym: str, data: Dict[str, Any], metric: str, first: int, last: int, question: str = "") -> List[str]:
    """A company's growth rate between two fiscal years from its financials (get_financials' data), with the working and the basis of its
    figures; a year FinLit does not hold is said so, never filled. Pure: tested."""
    from . import growth
    rows = growth.series(data)
    row, basis = rows.get(metric) or {}, ""
    rep = rows.get("eps_reported") or {} if metric == "eps" else {}
    if first in rep and last in rep:
        row, basis = rep, "reported"
    name = growth.NAME[metric]
    what = "EPS" if metric == "eps" else name
    missing = [f"FY{y:02d}" for y in (first, last) if y not in row]
    src = f"(FinLit's financials, finlitventures.com/stocks/{sym})"
    if missing:
        return [f"- {sym} {what}: FinLit's financials hold no figure for {' or '.join(missing)}, so the growth rate is not worked out {src}."]
    a, b, n = row[first], row[last], last - first
    amt = (lambda v: f"₹{v:,.2f}") if metric == "eps" else (lambda v: f"₹{v:,.0f} Cr")
    rate = growth.right_cagr(a, b, n)
    if rate is None:
        out = [f"- {sym} {what}: FY{first:02d} {amt(a)}, FY{last:02d} {amt(b)}; a loss at either end has no compound growth rate {src}."]
    else:
        out = [f"- {sym} {what}: FY{first:02d} {amt(a)}, FY{last:02d} {amt(b)}; compound annual growth (CAGR) of {rate:.1f}% a year over {n} "
               f"year{'s' if n != 1 else ''}, worked as ({b:g} ÷ {a:g})^(1/{n}) − 1 (in all {(b / a - 1) * 100:.1f}%) {src}."]
    if metric == "eps":
        if basis == "reported":
            out.append("- Basis: the EPS the company printed in its own filings, adjusted for each later bonus and split, so both years are on "
                       "today's share count.")
        else:
            prov = str(((data.get("epsBasis") or {}).get("provider")) or "").strip()
            if data.get("perShareOld"):       # task #935: a bonus or split these accounts do not have yet
                out.append(f"- Basis: {data.get('perShareBasis')}")
                return out
            out.append("- Basis: FinLit's per-share figures, already on today's share count after every later bonus and split; they are never "
                       "adjusted again." + (f" {prov}" if prov else ""))
        if re.search(r"\bbonus\b|\bsplit\b", question or "", re.I):
            out.append("- The bonus is already in these figures: halving the earlier year's EPS again would count it twice.")
    if _LIKE_FOR_LIKE.search(question or ""):
        out.append(f"- These are {sym}'s figures as reported; a like-for-like figure that leaves out one business is not in FinLit's data, so none "
                   "is given.")
    return out


async def _financials(gw: Any, sym: str) -> Dict[str, Any]:
    from . import tools as T
    got = await T.BY_NAME["get_financials"].handler(gw, {"symbol": sym, "period": "annual", "limit": 12})
    return got.data if isinstance(getattr(got, "data", None), dict) else {}


# OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B7): "What is the beta of a portfolio of 40% HDFC Bank, 30% Reliance
# Industries and 30% Infosys against the Nifty 50?" (N-beta) and "What is the correlation between the Nifty IT index and USD/INR over the last
# year?" (N-fx) got "not held" with no model, while FinLit keeps the closes and the risk sums (task #563, ask/risk.py: portfolio_risk and
# get_market_series, hand-checked in tests/test_ask_563.py). The no-key ladder reads those two tools the same way, and says their working, window
# and source. It describes how the series moved; never a forecast, never a suggestion of weights.
_BETA_ASK = re.compile(r"(?<!smart-)(?<!smart )\bbeta\b", re.I)     # "smart-beta ETFs" is a kind of fund, not a beta asked
_CORR_ASK = re.compile(r"\bcorrelat\w*", re.I)
_WEIGHT = re.compile(r"(?P<w>\d{1,3}(?:\.\d{1,2})?) ?%(?: (?:in|of|is|on))? (?P<name>[^,;?%\d]{2,60})")
# Where a weighted name ends: the first " and " / " plus " / " & " (or one at the very end), or " against " / " versus " / " vs " / " relative to ".
# Found with fixed-length patterns and cut with a slice, never "<separator> .*$" in a sub: that retries the scan to the end from every separator
# when it fails (a line break), quadratic in the length (CodeQL, "polynomial regular expression on uncontrolled data", 23 Dec 2026).
_WEIGHT_CUT = re.compile(r" (?:and|plus|&)(?: |$)| (?:against|versus|vs\.?|relative to) ", re.I)
_AGAINST = re.compile(r"\b(?:against|versus|vs\.?|relative to) (?:the )?(?P<b>[A-Za-z0-9&/ ]{2,30})", re.I)
_PAIR = re.compile(r"\bbetween (?:the )?(?P<a>[A-Za-z0-9&/ ]{2,30}) and (?:the )?(?P<b>[A-Za-z0-9&/ ]{2,30})|"
                   r"\bof (?:the )?(?P<c>[A-Za-z0-9&/ ]{2,30}) (?:with|and|to) (?:the )?(?P<d>[A-Za-z0-9&/ ]{2,30})", re.I)
_SERIES_CUT = re.compile(r" (?:index|over|in|during|for|since|across|from|this|last|past)\b", re.I)     # where a series' name ends (as above)
_RISK_LOOK = ((re.compile(r"\b(?:3|three) years?\b", re.I), "3y"), (re.compile(r"\b(?:2|two) years?\b", re.I), "2y"),
              (re.compile(r"\b(?:6|six) months?\b|\bhalf[- ]year\b", re.I), "6m"))
RISK_SCAN = 400


def _series(name: str) -> Optional[str]:
    """The risk tools' code for an index or USD/INR the words name, only when FinLit's own list names it (never a guessed code)."""
    from . import risk
    words = _cut(_SERIES_CUT, " ".join((name or "").split())).strip(" .")
    try:
        risk.series_code("NIF50")                           # fills the list of names once
    except Exception:
        return None
    return (risk._ALIAS or {}).get(risk._norm(words)) if words else None


def _cut(rx: "re.Pattern[str]", text: str) -> str:
    """text up to the first match of rx (a fixed-length pattern), else all of it: linear in the length. Pure: tested."""
    m = rx.search(text)
    return text[:m.start()] if m else text


def risk_ask(question: str) -> Optional[Dict[str, Any]]:
    """What the risk tools are asked by a question: {"kind": "beta", "weights": [(weight, words)], "benchmark", "lookback"} for a beta of named
    shares, or {"kind": "corr", "series": [code, code], "lookback"} for a correlation of two series FinLit keeps; else None. Pure: tested."""
    q = " ".join((question or "")[:RISK_SCAN].split())
    look = next((v for rx, v in _RISK_LOOK if rx.search(q)), "1y")
    if _CORR_ASK.search(q) and not _BETA_ASK.search(q):
        m = _PAIR.search(q)
        if not m:
            return None
        a, b = (m.group("a"), m.group("b")) if m.group("a") else (m.group("c"), m.group("d"))
        codes = [_series(a), _series(b)]
        if not all(codes) or codes[0] == codes[1]:
            return None
        if "USDINR" in codes and codes[0] == "USDINR":
            codes = codes[::-1]                              # the index first: USD/INR's beta and correlation are read against it
        return {"kind": "corr", "series": codes, "lookback": look}
    if not _BETA_ASK.search(q):
        return None
    weights = [(float(m.group("w")), _cut(_WEIGHT_CUT, m.group("name")).strip(" .")) for m in _WEIGHT.finditer(q)]
    m = _AGAINST.search(q)
    bench = _series(m.group("b")) if m else "NIF50"
    if not bench or bench == "USDINR":
        return None
    return {"kind": "beta", "weights": [(w, n) for w, n in weights if n], "benchmark": bench, "lookback": look}


def _pct(v: Any) -> str:
    return f"{v:+.2f}%" if isinstance(v, (int, float)) else "n/a"


def risk_lines(kind: str, data: Dict[str, Any], symbols: Sequence[str] = ()) -> List[str]:
    """The lines of a risk tool's result (portfolio_risk's or get_market_series' data), with the working, the window and the source. Pure:
    tested."""
    says = str((data.get("basis") or {}).get("says") or "")
    if kind == "beta":
        pf, bench = data.get("portfolio") or {}, data.get("benchmark") or {}
        hold = [h for h in data.get("holdings") or [] if h.get("weightPct")]
        bname = str(bench.get("name") or "the benchmark")
        mix = ", ".join(f"{h['weightPct']:g}% {h['holding']}" for h in hold)
        src = "FinLit's market data: NSE daily closes adjusted for splits and bonuses, and FinLit's index levels" + (
            f", finlitventures.com/stocks/{symbols[0]}" if symbols else "")
        what = f"the portfolio ({mix})" if len(hold) > 1 else (hold[0]["holding"] if hold else "the holding")
        out = [f"- Beta of {what} against the {bname}: {pf.get('beta')}, worked as {pf.get('betaWorking')} ({says}) ({src})."]
        if len(hold) > 1:
            out.append(f"- Each holding's beta against the {bname}: " + "; ".join(
                f"{h['holding']} {h.get('beta')} (volatility {h.get('volatilityPct')}% a year, {h.get('shareOfVariancePct')}% of the portfolio's "
                "variance)" for h in hold) + ".")
        out.append(f"- Volatility of {what}: {pf.get('volatilityPct')}% a year, correlation with the {bname} {pf.get('correlationWithBenchmark')}; "
                   f"the {bname}'s own volatility {bench.get('volatilityPct')}% a year.")
        out.append("- Beta is worked out as the covariance with the benchmark ÷ the benchmark's variance, on simple daily close-to-close returns "
                   "over the dates every series shares, with the weights held fixed. It describes how these shares moved over this window; it is "
                   "not a forecast and not a suggestion of weights.")
        return out
    rows = data.get("series") or []
    if len(rows) < 2:
        return []
    a, b = rows[0], rows[1]
    lvl = lambda r: f"{r.get('firstLevel'):,} to {r.get('lastLevel'):,}" if isinstance(r.get("firstLevel"), (int, float)) else "n/a"  # noqa: E731
    out = [f"- Correlation of the {a['series']}'s daily returns with {b['series']}'s: {b.get('correlationWithFirst')} ({says}) (FinLit's index "
           "levels and the FBIL reference rate as published by the RBI, finlitventures.com/markets).",
           f"- Over the same window the {a['series']} moved from {lvl(a)} ({_pct(a.get('changePct'))}), volatility {a.get('volatilityPct')}% a year; "
           f"{b['series']} from {lvl(b)} ({_pct(b.get('changePct'))}), volatility {b.get('volatilityPct')}% a year; {b['series']}'s beta against the "
           f"{a['series']} {b.get('betaVsFirst')}."]
    if "USDINR" in {a.get("code"), b.get("code")}:
        out.append("- USD/INR is the FBIL reference rate, set at about 1:30 pm IST each working day, so its day is not the same moment as a market "
                   "close. A correlation describes how the two moved together over this window; it is not a forecast.")
    return out


async def _risk_run(gw: Any, name: str, args: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """(data, "") from one risk tool, or (None, the tool's own plain-words reason) when it cannot work it out (a short history, a gap)."""
    from . import tools as T
    got = await T.run(gw, name, args)
    if got.get("error"):
        return None, str(got.get("text") or "")
    try:
        return json.loads(got["text"]).get("data") or {}, ""
    except (ValueError, TypeError):
        return None, ""


# a tool's reason is a finding only when the series were read and were too short ("These series share only 12 daily returns ..."); any other
# reason (a price being prepared, a load that failed, a timeout) is said as not read just now, never as something FinLit found
_RISK_FINDING = re.compile(r"^These (?:series|holdings and the benchmark) share only\b")


def _risk_why(what: str, why: str) -> List[str]:
    if not why or why.startswith("Invalid"):
        return []
    if _RISK_FINDING.match(why):
        return [f"- FinLit's {what}: {why}"]
    return [f"- FinLit could not read the {what} right now, so this is not worked out; nothing is guessed. Ask again in a few minutes."]


async def risk_read(gw: Any, ask: Dict[str, Any], named: Sequence[str]) -> List[str]:
    """The lines for a risk ask: the shares a beta names found in FinLit's list (each weight's own words; one named share alone counts 100%),
    the tool read, and its lines; a share not found or a series FinLit cannot work out said so, never filled."""
    from . import companies
    if ask["kind"] == "corr":
        data, why = await _risk_run(gw, "get_market_series", {"series": ask["series"], "lookback": ask["lookback"]})
        if data is None:
            return _risk_why("index and USD/INR series", why)
        return risk_lines("corr", data)
    holdings: List[Dict[str, Any]] = []
    for w, words in ask["weights"]:
        found = await companies.named_in(gw, words, limit=1)
        if not found:
            return [f"- FinLit's list of companies does not name \"{words}\", so the portfolio's beta is not worked out."]
        holdings.append({"symbol": found[0], "weight": w})
    if not holdings:
        syms = list(dict.fromkeys(x.upper() for x in named if x))
        if len(syms) != 1:
            return []                                        # several shares with no weights: equal weights would be a guess
        holdings = [{"symbol": syms[0], "weight": 100}]
    data, why = await _risk_run(gw, "portfolio_risk", {"holdings": holdings, "benchmark": ask["benchmark"], "lookback": ask["lookback"]})
    if data is None:
        return _risk_why("share and index prices", why)
    return risk_lines("beta", data, [h["symbol"] for h in holdings])


# OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B6): "Why did Adani group stocks fall sharply today?" (NEW-03) and "What did
# SEBI change at its latest board meeting?" (NEW-10) got "not held" with no model, while FinLit's Global Desk stores the day's stories (headline,
# outlets, first seen, lead link; never an article's text; ask/world.py get_world_stories). The no-key ladder reads the stories naming the
# subject and quotes each as its outlet's headline, with when and its links. A cause is only ever the outlet's own headline, never inferred;
# no story naming it is said so by name.
_MOVER = re.compile(r"\bwhy (?:did|is|are|was|were|have|has) (?:the )?(?P<who>[A-Za-z&.' -]{2,40}?)(?: group)?(?: stocks?| shares?)? "
                    r"(?:fall|fell|falling|drop|dropped|dropping|slump\w*|crash\w*|tank\w*|plunge\w*|sink|sank|rise|rose|rising|rall\w+|jump\w*|"
                    r"surge\w*|soar\w*|gain\w*)\b", re.I)
_MARKET_WORDS = re.compile(r"^(?:stock )?markets?$|^(?:nifty|sensex|indian market|stocks|shares|it|they|this stock|the stock)$", re.I)
_REGULATOR = re.compile(r"\b(?P<who>sebi|rbi|irdai|pfrda)\b[^?]{0,60}\b(?:board meeting|chang\w*|announc\w*|circular|new rules?|decid\w*|approv\w*)\b|"
                        r"\b(?:chang\w*|announc\w*|decid\w*|approv\w*)\b[^?]{0,40}\b(?P<who2>sebi|rbi|irdai|pfrda)\b", re.I)
_TODAY = re.compile(r"\btoday\b|\btoday's\b|\bthis morning\b|\bnow\b", re.I)
# the desk keeps the last 72 hours: only a question about now is asked of it ("What RBI rules changed in 2026", "when did the repo rate last
# change", "Why did Maruti's margins fall this quarter" are not)
_RECENT = re.compile(r"\btoday\b|\btoday's\b|\byesterday\b|\bthis (?:morning|week)\b|\bovernight\b|\blatest\b|\bjust\b|\brecently\b|"
                     r"\bboard meeting\b", re.I)
STORIES_SHOWN = 5


def news_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"words", "hours", "who"} for a question asking why a named company or group moved, or what a regulator changed; else None. Pure:
    tested."""
    q = " ".join((question or "")[:300].split())
    if not _RECENT.search(q):
        return None
    m = _MOVER.search(q)
    if m:
        who = re.sub(r"(?i)\b(?:group|stocks?|shares?)\b", "", m.group("who")).strip(" .'")
        if who and "'" not in who and not _MARKET_WORDS.match(who):          # "Maruti's margins" is a figure, not a share's move
            return {"words": who, "hours": 24 if _TODAY.search(q) else 72, "who": f"{who} group" if " group" in m.group(0).lower() else who}
        return None
    m = _REGULATOR.search(q)
    if m:
        who = (m.group("who") or m.group("who2")).upper()
        return {"words": who, "hours": 24 if _TODAY.search(q) else 72, "who": who}
    return None


def news_lines(ask: Dict[str, Any], data: Dict[str, Any]) -> List[str]:
    """The Global Desk's stories naming the subject, each as its outlet's headline with when and its links; none said so. Pure: tested."""
    rows = [r for r in data.get("stories") or [] if r.get("title")][:STORIES_SHOWN]
    window = "the last 24 hours" if ask["hours"] == 24 else f"the last {ask['hours']} hours"
    if not rows:
        return [f"- FinLit's Global Desk holds no story naming {ask['who']} in {window}, so no reason is given; nothing is guessed "
                "(finlitventures.com/world)."]
    out = [f"- FinLit's Global Desk stories naming {ask['who']} in {window}, as their outlets headlined them; the reason is only what a "
           "headline itself says, never added by FinLit:"]
    for r in rows:
        who = r.get("leadOutlet") or "an outlet"
        when = f", first reported {r['firstReported']}" if r.get("firstReported") else ""
        many = f", {r['outlets']}" if r.get("outlets") else ""
        off = f", official release: {r['officialSource']}" if r.get("official") and r.get("officialSource") else ""
        link = f"; {r['leadUrl']}" if r.get("leadUrl") else ""
        out.append(f"- {who}: \"{r['title']}\"{when}{many}{off} (finlitventures.com{r.get('page') or '/world'}{link}).")
    return out


# OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B9): "Which companies raised money through QIPs and block deals this
# quarter?" (DEA-17) got "not held" with no model, while FinLit keeps NSE's block and bulk deals (get_bulk_block_deals, market_deals) and the
# exchange filings in which a company announces a QIP (get_news_and_filings). Both are read for the period asked. A block deal is a trade of
# existing shares between holders, not money the company raised, and is labelled so; either store empty is said so by name.
_DEALS_ASK = re.compile(r"\b(?P<qip>qips?|qualified institutional placements?)\b|\b(?P<kind>block|bulk) deals?\b", re.I)
_DEALS_PERIOD = ((re.compile(r"\btoday\b", re.I), "today"), (re.compile(r"\bthis week\b|\blast 7 days\b", re.I), "week"),
                 (re.compile(r"\bthis month\b|\blast 30 days\b", re.I), "month"), (re.compile(r"\bthis quarter\b|\blast 3 months\b", re.I), "quarter"),
                 (re.compile(r"\bthis year\b|\blast 12 months\b", re.I), "year"))
DEALS_SHOWN = 8


def deals_ask(question: str, today: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    """{"qip", "deals" (block, bulk or None), "since" (a date), "period" (words)} for a question about QIPs or block/bulk deals over a period it
    names; None for a question about what a term means, or with no period. Pure: tested."""
    from datetime import date, timedelta
    q = " ".join((question or "")[:300].split())
    hits = list(_DEALS_ASK.finditer(q))
    if not hits or _CONCEPT_ASK.search(q):
        return None
    period = next((v for rx, v in _DEALS_PERIOD if rx.search(q)), None)
    if not period:
        return None
    d = today or date.today()
    since = {"today": d, "week": d - timedelta(days=6), "month": d.replace(day=1), "quarter": date(d.year, 3 * ((d.month - 1) // 3) + 1, 1),
             "year": date(d.year, 4, 1) if d.month >= 4 else date(d.year - 1, 4, 1)}[period]
    words = {"today": "today", "week": "the last 7 days", "month": "this month", "quarter": f"this quarter (since {since.day} {since:%b %Y})",
             "year": f"this financial year (since {since.day} {since:%b %Y})"}[period]
    kinds = {m.group("kind").lower() for m in hits if m.group("kind")}
    return {"qip": any(m.group("qip") for m in hits), "deals": ("block" if kinds == {"block"} else "bulk" if kinds == {"bulk"} else "all") if kinds else None,
            "since": since, "days": max(1, (d - since).days + 1), "period": words}


def _deal_cr(v: Any) -> str:
    return f"₹{v:,.0f} Cr" if isinstance(v, (int, float)) and v >= 10 else (f"₹{v:,.2f} Cr" if isinstance(v, (int, float)) else "")


def deals_lines(ask: Dict[str, Any], deals: Optional[Dict[str, Any]], filings: Optional[Dict[str, Any]]) -> List[str]:
    """The deals and the QIP filings for the period, each with its date and source; a store read and empty said so; a store not read said as
    not read right now.
    Pure: tested."""
    out: List[str] = []
    if ask.get("deals") and deals is None:                 # a store not read is said as not read, never as empty
        out.append("- FinLit could not read its deals data right now, so no deal is listed; nothing is guessed. Ask again in a few minutes.")
    if ask.get("deals") and deals is not None:
        kind = {"block": "Block deals", "bulk": "Bulk deals"}.get(ask["deals"], "Bulk and block deals")
        rows = (deals.get("deals") or [])[:DEALS_SHOWN]
        if rows:
            out.append(f"- {kind} on NSE {ask['period']}, largest first, from FinLit's deals data (finlitventures.com/markets/block-bulk-deals). These "
                       "are trades of existing shares between holders, not money the company raised:")
            for r in rows:
                who = " ".join(x for x in (str(r.get("client") or ""), str(r.get("side") or "").lower()) if x)
                pct = f", {r['pctEquity']}% of its equity" if isinstance(r.get("pctEquity"), (int, float)) else ""
                out.append(f"- {r.get('day')}: {r.get('name') or r.get('symbol')} ({r.get('symbol')}), {who} {r.get('qty'):,} shares at ₹{r.get('price')}, "
                           f"{_deal_cr(r.get('valueCr'))}{pct}." if isinstance(r.get("qty"), (int, float)) else
                           f"- {r.get('day')}: {r.get('name') or r.get('symbol')} ({r.get('symbol')}), {who}, {_deal_cr(r.get('valueCr'))}{pct}.")
        else:
            out.append(f"- FinLit's deals data holds no {kind.lower()} {ask['period']}; nothing is guessed (finlitventures.com/markets/block-bulk-deals).")
    if ask.get("qip") and filings is None:
        out.append("- FinLit could not read its News & filings right now, so no QIP filing is listed; nothing is guessed. Ask again in a few minutes.")
    if ask.get("qip") and filings is not None:
        since = ask["since"].isoformat()
        rows = [r for r in filings.get("items") or [] if str(r.get("date") or "")[:10] >= since
                and re.search(r"\bqip\b|qualified institution", f"{r.get('title') or ''} {r.get('category') or ''}", re.I)][:DEALS_SHOWN]
        if rows:
            out.append(f"- Exchange filings about a QIP {ask['period']}, from FinLit's News & filings (finlitventures.com/news), each in the company's "
                       "own words:")
            out += [f"- {str(r.get('date'))[:10]}: {r.get('company') or r.get('symbol')} ({r.get('symbol')}): \"{r.get('title')}\""
                    + (f" ({r['link']})" if r.get("link") else "") + "." for r in rows]
        else:
            first = next((i for i, x in enumerate(out) if re.match(r"- \d{4}-\d{2}-\d{2}: |- \d{1,2} [A-Z][a-z]{2} \d{4}: ", x)), None)
            if first is None or not branch_rules():
                out.append(f"- FinLit's News & filings holds no exchange filing about a QIP {ask['period']}; nothing is guessed (finlitventures.com/news).")
            else:                                          # DEA-17 (the coordinator, 28 Dec 2026, point 6): line one says QIPs aren't held, then the deals
                deal = {"block": "block deal", "bulk": "bulk deal"}.get(ask.get("deals") or "", "deal")
                day, _, rest = out[first][2:].partition(": ")
                out[first] = (f"- FinLit's News & filings holds no exchange filing about a QIP {ask['period']} (finlitventures.com/news); the largest "
                              f"{deal} {ask['period'].split(' (')[0]} was on {day}: {rest}")
    return out


# OWN-AI B8 (the coordinator's go, 23 Dec 2026): "which F&O stocks are seeing long build-up / the biggest OI change today" is answered on the
# Trading Lab's Order Flow page (lab/flow.py: every few minutes in market hours, each F&O stock's price change, its futures' open interest change
# against the previous close, and the build-up those two give). With no model it was never read. It is read here AS THE MEMBER: the Lab is open
# by invitation (lab/access.lab_ctx), so a member with a grant gets the lists, described (price change, OI change, time, source; never a call),
# and everyone else, signed in or not, gets the line that says the Lab is open by invitation. Nothing is read around the grant.
_FLOW_KIND = (("long_buildup", r"\blong build[- ]?ups?\b"), ("short_buildup", r"\bshort build[- ]?ups?\b"),
              ("short_covering", r"\bshort[- ]covering\b"), ("long_unwinding", r"\blong unwinding\b"))
_FLOW_ASK = re.compile(r"\b(?:long|short) build[- ]?ups?\b|\bshort[- ]covering\b|\blong unwinding\b|\border flow\b|"
                       r"\b(?:oi|open interest) (?:change|changes|build[- ]?ups?|added|addition|rising|rise|falling|fall|jump\w*|surge\w*)\b|"
                       r"\b(?:rising|falling|highest|biggest|largest|most) (?:oi|open interest)\b|\boi gainers?\b", re.I)
FLOW_SHOWN = 8
FLOW_LABEL = {"long_buildup": "long build-up (price up, open interest up)", "short_buildup": "short build-up (price down, open interest up)",
              "short_covering": "short covering (price up, open interest down)", "long_unwinding": "long unwinding (price down, open interest down)"}
FLOW_INVITE = ("- The Trading Lab, where FinLit's Order Flow (open interest and build-up of F&O stocks) is, is open by invitation, and this "
               "account does not have it, so that is not given here. Ask the FinLit team for access (finlitventures.com/lab).")
FLOW_UNREAD = "- FinLit could not read its Order Flow right now, so no stock is listed; nothing is guessed. Ask again in a few minutes."


def flow_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"kinds": the build-ups it names (none: all)} for a question about F&O stocks' open interest or build-up as the Order Flow shows it; None for a question
    about what a term means, or about something else. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _FLOW_ASK.search(q) or _CONCEPT_ASK.search(q):
        return None
    return {"kinds": [k for k, rx in _FLOW_KIND if re.search(rx, q, re.I)]}


def flow_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], error: str = "") -> List[str]:
    """The Order Flow's stocks for the question (one build-up, or all), largest open-interest change first, each with its price change, its OI
    change, the snapshot's time and the source; no grant said as the Lab's invitation, a read that failed as not read. Pure: tested."""
    if data is None:
        return [FLOW_INVITE if "open by invitation" in (error or "") else FLOW_UNREAD]
    if not data.get("ready"):
        why = " ".join(str(data.get("reason") or "").split())
        return [f"- FinLit's Order Flow holds no snapshot for today yet; nothing is guessed. {why} (finlitventures.com/lab/flow)"]
    day, at = str(data.get("tradeDay") or ""), str(data.get("takenAt") or "")[11:16]
    kinds = list(ask.get("kinds") or [])
    rows = [r for r in data.get("stocks") or [] if isinstance(r, dict) and isinstance(r.get("oiChangePct"), (int, float))
            and isinstance(r.get("changePct"), (int, float)) and (not kinds or r.get("buildup") in kinds)]
    rows.sort(key=lambda r: (-abs(r["oiChangePct"]), str(r.get("symbol"))))
    what = " or ".join(FLOW_LABEL[k] for k in kinds) if kinds else "the largest open-interest changes"
    when = f"at {at} IST on {day}" if at else f"on {day}"
    if not rows:
        return [f"- FinLit's Order Flow {when} shows no F&O stock in {what}; nothing is guessed (finlitventures.com/lab/flow)."]
    out = [f"- F&O stocks in {what}, from FinLit's Order Flow {when} (exchange quotes read every few minutes; open interest of the current and "
           "next futures contracts against the previous close), largest open-interest change first. A description of price and open interest, "
           "never a call to trade (finlitventures.com/lab/flow):"]
    for r in rows[:FLOW_SHOWN]:
        b = str(r.get("buildup") or "").replace("_", " ").replace("buildup", "build-up")
        out.append(f"- {r.get('name') or r.get('symbol')} ({r.get('symbol')}): price {r['changePct']:+.2f}%, futures open interest "
                   f"{r['oiChangePct']:+.1f}%" + (f", {b}" if b and len(kinds) != 1 else "") + ".")
    return out


# OWN-AI B10 (the coordinator's go, 23 Dec 2026): "how is my portfolio doing today", "what is on my watchlist" was "not held" with no model,
# though the member's own lists are on FinLit. They are read here AS THE MEMBER (get_my_portfolio, get_my_watchlists: /api/me/state and
# /api/portfolio/overview, which applies the plan), so one member can only ever read their own lists. The answer carries a get_my_* tool, so it
# is marked personal; the no-key answer is never cached or kept (ask/api.data_answer). A plan without the Equity portfolio gets the plan's line,
# as the honest reply (never counted). Describes, never advises: what is held, its price and day's move, its share of the value; never a verdict.
_MY_PORTFOLIO = re.compile(r"\bmy (?:equity )?(?:portfolio|holdings|stocks|shares)\b|\bwhat (?:do|did) i (?:own|hold)\b|\bstocks i (?:own|hold)\b|"
                           # the member's own in Hinglish (the coordinator, 26 Dec 2026): "Mere paas kaunse share hain", "meri holdings dikhao"
                           r"\bmere paas (?:kaunse|kaun se|konse|kon se|kya|kitne|kitna) (?:share|shares|stocks?)\b|\bmeri (?:holdings?|portfolio)\b|"
                           r"\bmera portfolio\b|\bmere (?:share|shares|stocks?) (?:kaunse|kaun se|konse|kya|dikhao)\b", re.I)
_MY_WATCH = re.compile(r"\bmy watch ?lists?\b|\bon my watch ?list\b", re.I)
# hypotheticals, advice, verdicts and the measures other rungs answer (risk: B7's portfolio risk; exposure: get_my_exposure)
_MY_NOT = re.compile(r"\bif\b|\bshould\b|\bwould\b|\bcould\b|\bgood\b|\bbad\b|\bsafe\b|\bmean\b|\bbeta\b|\bsharpe\b|\bsortino\b|\bdrawdown\b|"
                     r"\bvolatil\w*|\brisk\w*|\bxirr\b|\bfactor\b|\bexposed\b|\bexposure\b|\bdepend\w*|\bprofit\w*|\bsales\b|\brevenue\b|\b(?:19|20)\d\d\b|"
                     # a buy that has not happened, or a definition in the same question ("What is a share, and what do I own when I buy one?",
                     # AI-CONTENT's find, 26 Dec 2026): what a share is, not the member's list. The question's spaces are collapsed first (my_ask).
                     r"\b(?:when|once|after|before) (?:i|you|we|one) (?:buy|buys|bought|purchase|invest|get)\b|\bby (?:buying|purchasing)\b|"
                     r"\bwhat (?:is|are) (?:a|an)\b",
                     re.I)
MY_SHOWN = 15
# the plans that open "the shares you own" (auth.entitlements.AREAS "eq": the Equity portfolio and watchlists), in the gate's own words
# (auth.routes.need_area)
MY_PLANS = frozenset({"equity", "combined", "gold", "platinum"})
MY_PLAN_LINE = ("- Your Equity portfolio and watchlists on FinLit are part of the Equity Portfolio, combined, Gold and Platinum plans, so they "
                "are not read for this account (finlitventures.com/pricing).")


# The coordinator (29 Dec 2026, 16:16 IST, 3): "my shares" in a "what happens / how / can I" question with no company and no word for the
# member's own list is any holder's shares, never the portfolio. "How are my shares doing?" and "What happened to my portfolio today?" stay own.
_GENERAL_MINE = re.compile(r"^(?:what happens\b|how (?:do|does|is|are|will|would|can)\b|can i\b)", re.I)
_MINE_STATE = re.compile(r"\b(?:portfolio|holdings?|watch ?lists?|doing|today|now|performing|perform|worth|value|total|show|list|how many|"
                         r"how much|did|happened|this (?:week|month|year))\b", re.I)


def general_mine(question: str) -> bool:
    """Whether "my shares" is any holder's: a what-happens, how or can-I question that names no company and no state of the member's own
    list. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _GENERAL_MINE.search(q) or _MINE_STATE.search(q):
        return False
    return not any(w[:1].isupper() for w in re.findall(r"[A-Za-z][\w&'.-]*", q)[1:] if w != "I")


def my_ask(question: str) -> Optional[str]:
    """"portfolio" or "watchlist" for a question about the member's own saved list as it stands; None for a hypothetical, advice, a verdict
    or a measure another rung answers. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if _MY_NOT.search(q):
        return None
    if branch_rules() and general_mine(q):
        return None                                   # "What happens to my shares in a merger?": any holder's shares (#2923)
    if _MY_WATCH.search(q):
        return "watchlist"
    return "portfolio" if _MY_PORTFOLIO.search(q) else None


def _inr(x: float) -> str:
    return f"₹{x:,.2f}" if abs(x) < 1e7 else f"₹{x / 1e7:,.2f} Cr"


def my_lines(kind: str, data: Optional[Dict[str, Any]], error: str = "", plan: str = "", admin: bool = False) -> List[str]:
    """The member's own list, described: each holding with its saved quantity, price, day's move (with its date) and share of the value when
    quantities are saved; each watchlist with its companies by name. Empty, a plan without it (`plan`: the member's plan key, as /api/auth/me
    gives it), or a read that failed: each said so. Pure: tested."""
    if (plan and plan not in MY_PLANS and not admin) or "plan_required" in (error or "") or "part of the Equity Portfolio" in (error or "") \
            or "not included in this member's plan" in (error or ""):
        return [MY_PLAN_LINE]
    if data is None:
        what = "Equity portfolio" if kind == "portfolio" else "watchlists"
        return [f"- FinLit could not read your {what} right now, so nothing from it is given; nothing is guessed. Ask again in a few minutes."]
    if kind == "watchlist":
        lists = [x for x in data.get("lists") or [] if x.get("companies") or x.get("symbols")]
        if not lists:
            return ["- Your watchlists on FinLit hold no companies yet; nothing is guessed (Workspace > Watchlist, finlitventures.com/watchlist)."]
        out = ["- Your watchlists on FinLit, as you saved them (finlitventures.com/watchlist):"]
        for x in lists[:MY_SHOWN]:
            names = [f"{c['name']} ({c['symbol']})" if c.get("name") else str(c.get("symbol") or c.get("code")) for c in x.get("companies") or []]
            names = names or [str(s) for s in x.get("symbols") or []]
            out.append(f"- {x.get('name') or 'Watchlist'}: " + ", ".join(names[:MY_SHOWN]) + (f" and {len(names) - MY_SHOWN} more" if len(names) > MY_SHOWN else "") + ".")
        return out
    rows = [h for h in data.get("holdings") or [] if h.get("symbol")]
    if not rows:
        return ["- Your Equity portfolio on FinLit holds no shares yet; nothing is guessed (Workspace > Equity portfolio, finlitventures.com/holdings)."]
    vals = {}
    for h in rows:
        f = h.get("figures") or {}
        if isinstance(h.get("quantity"), (int, float)) and isinstance(f.get("price"), (int, float)):
            vals[h["symbol"]] = h["quantity"] * f["price"]
    total = sum(vals.values())
    whole = len(vals) == len(rows) and total > 0
    head = f"- Your Equity portfolio on FinLit holds {len(rows)} compan{'y' if len(rows) == 1 else 'ies'}"
    head += (f", worth {_inr(total)} at FinLit's latest prices" if whole else
             " (quantities are not saved for every holding, so no total or shares of the value are worked out)" if vals or len(rows) else "")
    out = [head + "; largest first where values are known (finlitventures.com/holdings):"]
    rows.sort(key=lambda h: (-vals.get(h["symbol"], -1), h["symbol"]))
    for h in rows[:MY_SHOWN]:
        f = h.get("figures") or {}
        name = f.get("name") or h["symbol"]
        if f.get("status") not in (None, "ready") or not isinstance(f.get("price"), (int, float)):
            out.append(f"- {name} ({h['symbol']}): " + str(f.get("reason") or "FinLit has no price for it right now.").rstrip(".") + ".")
            continue
        bits = [f"{h['quantity']:g} shares" if isinstance(h.get("quantity"), (int, float)) else "no quantity saved", f"price {_inr(f['price'])}"]
        if isinstance(f.get("changePct"), (int, float)):
            bits.append(f"{f['changePct']:+.2f}% on the day" + (f" (as of {str(f['priceAsOf'])[:10]})" if f.get("priceAsOf") else ""))
        if whole:
            bits.append(f"{vals[h['symbol']] / total * 100:.1f}% of the portfolio's value")
        out.append(f"- {name} ({h['symbol']}): " + ", ".join(bits) + ".")
    if len(rows) > MY_SHOWN:
        out.append(f"- And {len(rows) - MY_SHOWN} more holdings on the Equity portfolio page.")
    return out


# OWN-AI B11 (the coordinator's queue, 23 Dec 2026): mutual funds with no model. "Which flexi-cap funds have the highest 5-year returns?", "the
# lowest expense ratio large-cap funds", "What is the expense ratio and exit load of Parag Parikh Flexi Cap Fund?" were "not held", though FinLit
# keeps every scheme (AMFI NAVs, returns worked out by FinLit, expense ratios, size, exit loads). They are read from the fund list's own route
# (/api/mf: a sub-category and a sort, or a name; Direct plan, Growth option, as the Mutual funds page lists them first) and described: past
# returns with their date, expense ratio, size, exit load. Never "the best fund", never which to buy.
FUND_SUBS: Tuple[Tuple[str, str, str], ...] = (
    (r"\blarge (?:and|&) mid[- ]?caps?\b", "large-mid-cap", "Large & Mid Cap"), (r"\bflexi[- ]?caps?\b", "flexi-cap", "Flexi Cap"),
    (r"\blarge[- ]?caps?\b", "large-cap", "Large Cap"), (r"\bmid[- ]?caps?\b", "mid-cap", "Mid Cap"), (r"\bsmall[- ]?caps?\b", "small-cap", "Small Cap"),
    (r"\bmulti[- ]?caps?\b", "multi-cap", "Multi Cap"), (r"\belss\b|\btax[- ]sav(?:er|ing)\b", "elss", "ELSS (Tax Savings)"),
    (r"\bfocused\b", "focused", "Focused"), (r"\bvalue funds?\b", "value", "Value"), (r"\bcontra\b", "contra", "Contra"),
    (r"\bdividend yield\b", "dividend-yield", "Dividend Yield"), (r"\bindex funds?\b", "index-funds", "Index Funds"),
    (r"\bliquid funds?\b", "liquid", "Liquid"), (r"\bovernight funds?\b", "overnight", "Overnight"), (r"\bgilt funds?\b", "gilt", "Gilt"),
    (r"\barbitrage\b", "arbitrage", "Arbitrage"), (r"\bbalanced advantage\b", "balanced-advantage", "Balanced Advantage / Dynamic Asset Allocation"),
    (r"\baggressive hybrid\b", "aggressive-hybrid", "Aggressive Hybrid"), (r"\bmulti[- ]asset\b", "multi-asset", "Multi Asset Allocation"),
    (r"\bcorporate bond\b", "corporate-bond", "Corporate Bond"), (r"\bshort duration\b", "short-duration", "Short Duration"),
    (r"\bmoney market\b", "money-market", "Money Market"), (r"\bcredit risk\b", "credit-risk", "Credit Risk"),
    (r"\bbanking (?:and|&) psu\b", "banking-psu", "Banking & PSU"), (r"\bequity savings\b", "equity-savings", "Equity Savings"),
)
_FUND_RANK = re.compile(r"\b(?:which|top|highest|lowest|largest|biggest|smallest|cheapest|list|rank\w*|best[- ]performing)\b", re.I)
# advice, a verdict on one fund for the member, a hypothetical, or a measure the list does not hold (benchmark, rolling returns, tracking error)
_FUND_NOT = re.compile(r"\bshould\b|\bbuy\b|\binvest in\b|\bfor me\b|\bif\b|\bwould\b|\bbenchmark\b|\brolling\b|\btracking\b|\betfs?\b|\bnfo\b|"
                       r"\bmanager\b|\bhold(?:s|ing)?\b|\bbought\b|\bsold\b", re.I)
_FUND_NAMED = re.compile(r"((?:[A-Z][A-Za-z&.'-]*\s+){1,6})(?:Fund|Scheme)\b")
FUNDS_SHOWN = 8


def fund_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"sub", "label", "sort", "dir", "years"} for a ranking of one sub-category, or {"name"} for one scheme named in full ("... Flexi Cap Fund");
    None for advice, a hypothetical, an ETF, or a measure the fund list does not hold. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if _FUND_NOT.search(q) or not re.search(r"\bfunds?\b|\bschemes?\b|\belss\b", q, re.I):
        return None
    m = _FUND_NAMED.search(q)
    name = " ".join(m.group(1).split()) if m else ""
    if name and name.split()[0].lower() not in ("which", "what", "the", "top", "list", "best", "is", "are", "how", "show"):
        return {"name": name}
    sub = next(((k, label) for rx, k, label in FUND_SUBS if re.search(rx, q, re.I)), None)
    if not sub or not _FUND_RANK.search(q):
        return None
    years = next((n for n, rx in ((1, r"\b(?:1|one)[- ]years?\b|\b1y\b|\blast year\b"), (3, r"\b(?:3|three)[- ]years?\b|\b3y\b"),
                                  (5, r"\b(?:5|five)[- ]years?\b|\b5y\b")) if re.search(rx, q, re.I)), 5)
    if re.search(r"\bexpense ratio\b|\bcheapest\b|\blowest cost\b|\bter\b", q, re.I):
        sort, d = "ter", "asc"
    elif re.search(r"\blargest\b|\bbiggest\b|\bsize\b|\baum\b|\bassets\b", q, re.I):
        sort, d = "aum", "desc"
    else:
        sort, d = f"r{years}y", "desc"
    return {"sub": sub[0], "label": sub[1], "sort": sort, "dir": d, "years": years}


def _fund_line(f: Dict[str, Any], years: int = 5) -> str:
    bits = []
    for n in (1, 3, 5):
        v = f.get(f"r{n}y")
        if isinstance(v, (int, float)):
            bits.append(f"{n}-year return {v:+.2f}%" + (" a year" if n > 1 else ""))
    if f.get("retDate") and bits:
        bits[-1] += f" (to {f['retDate']})"
    if isinstance(f.get("ter"), (int, float)):
        bits.append(f"expense ratio {f['ter']:.2f}%" + (f" (as of {f['terDate']})" if f.get("terDate") else ""))
    if isinstance(f.get("aum"), (int, float)):
        bits.append(f"size ₹{f['aum']:,.0f} Cr" + (f" (as of {f['aumAsOf']})" if f.get("aumAsOf") else ""))
    ex = ((f.get("x") or {}).get("exit") if isinstance(f.get("x"), dict) else None) or {}
    if isinstance(ex, dict) and isinstance(ex.get("pct"), (int, float)):
        bits.append(f"exit load {ex['pct']:g}%" + (f" within {ex['days']} days" if ex.get("days") else ""))
    elif isinstance(ex, dict) and ex.get("state") == "nil":
        bits.append("no exit load")
    held = f" ({', '.join(str(x) for x in f['retHeld'])} return held back while FinLit checks it)" if f.get("retHeld") else ""
    return f"- {f.get('name')} ({f.get('amc')}): " + ("; ".join(bits) or "no figure held yet") + held + "."


def fund_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """A sub-category's schemes in the order asked, or the one scheme named, each with its past returns (dated), expense ratio, size and exit
    load, from FinLit's fund data; nothing found or a read that failed said so. Pure: tested."""
    if data is None:
        return ["- FinLit could not read its mutual fund data right now, so no fund is listed; nothing is guessed. Ask again in a few minutes."]
    rows = [r for r in data.get("items") or [] if isinstance(r, dict) and r.get("name")]
    src = "FinLit's mutual fund data (AMFI NAVs; returns are each fund's own past performance, worked out by FinLit)"
    if ask.get("name"):
        words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", ask["name"]) if len(w) > 1]
        hit = next((r for r in rows if all(w in str(r.get("name") or "").lower() for w in words)), None)
        if not hit:
            return [f"- FinLit's fund list holds no scheme named \"{ask['name']} Fund\"; nothing is guessed (finlitventures.com/funds)."]
        return [f"- {hit.get('name')}, {hit.get('plan') or 'Direct'} plan, from {src} (finlitventures.com/funds/{hit.get('code')}):",
                _fund_line(hit)]
    if not rows:
        return [f"- FinLit's fund list holds no {ask['label']} fund with this figure; nothing is guessed (finlitventures.com/funds)."]
    by = {"ter": "lowest expense ratio first", "aum": "largest first"}.get(ask["sort"], f"highest {ask['years']}-year return first")
    out = [f"- {ask['label']} funds, Direct plan, Growth option, {by}, from {src}. Past returns do not say what a fund will do; this is a list, "
           "not a recommendation (finlitventures.com/funds):"]
    return out + [_fund_line(r, ask["years"]) for r in rows[:FUNDS_SHOWN]]


# OWN-AI B12 (the coordinator's queue, 23 Dec 2026): IPOs with no model. "Which IPOs open this week, and what are their price bands and lot sizes?"
# (DEA-01), "How have this year's IPOs done after listing?" (DEA-07) and "How many times was the <name> IPO subscribed?" were "not held", though the
# IPOs page keeps every issue (/api/ipos/history: dates, price band, lot, size with fresh issue and offer for sale, subscription by category,
# listing gain and the return since, from the exchanges' own files and FinLit's daily closes). Described with dates and sources; never whether to
# apply. GMP, when given, is said as the informal grey-market figure it is.
_IPO = re.compile(r"\bipos?\b|\bpublic issues?\b", re.I)
_IPO_NOT = re.compile(r"\bshould\b|\bapply\b|\bworth\b|\bpriced high\b|\bvaluation\b|\bcompared? with\b|\bpeers?\b|\bthis ipo\b|\bfunding\b|"
                      r"\bexit\w*\b|\bwhat is an? ipo\b|\bhow (?:do|does|to) (?:i |an? )?(?:ipo|apply|bid)\b|\bif\b", re.I)
_IPO_SOON = re.compile(r"\b(?:open|opening|upcoming|coming|next|this week|calendar|current|live)\b", re.I)
_IPO_AFTER = re.compile(r"\bafter listing\b|\blisting gains?\b|\bperformed\b|\bdone after\b|\bhow have\b|\bsince listing\b|\blisted this year\b", re.I)
_IPO_NAMED = re.compile(r"\b(?:the )?((?:[A-Z][\w&.'-]*\s+){1,5})IPO\b")
IPOS_SHOWN = 10


def ipo_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"kind": "soon"} (open and upcoming; "week": only those open or opening in the next 7 days), {"kind": "after"} (this year's listings and
    how they did), or {"kind": "one", "name"} (one issue named); "sme" when the question names the SME board. None for advice, a verdict on price,
    "this IPO" with no name, or a term. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _IPO.search(q) or _IPO_NOT.search(q):
        return None
    sme = bool(re.search(r"\bsme\b", q, re.I))
    m = _IPO_NAMED.search(q)
    name = " ".join(m.group(1).split()) if m else ""
    if name and name.split()[0].lower() not in ("which", "what", "how", "the", "sme", "mainboard", "upcoming", "open", "new", "recent", "list", "show"):
        return {"kind": "one", "name": name, "sme": sme}
    if _IPO_AFTER.search(q):        # a period is needed (DEA-07 "this year's"); a kind of company ("new-age tech", VCS-16) is not held by kind
        if re.search(r"\bthis year\b|\bthis year's\b|\brecent(?:ly)?\b", q, re.I) and not re.search(r"\bnew[- ]age\b|\btech\b", q, re.I):
            return {"kind": "after", "sme": sme}
        return None
    if _IPO_SOON.search(q):
        return {"kind": "soon", "week": bool(re.search(r"\bthis week\b|\bnext (?:7|seven) days\b", q, re.I)), "sme": sme}
    return None


# WRITER (the coordinator, 28 Dec 2026, point 3, ruling 3 and its condition 2): "How have Indian new-age tech IPOs performed after listing?"
# (VCS-16). FinLit's IPO record carries the IPO source's own sector label, not a "new-age tech" tag, so the issues are not sorted by that kind:
# the year's listings as a whole are given, and line one says FinLit doesn't sort IPOs by it. ipo_ask itself still reads no kind of company.
_IPO_KIND = re.compile(r"\b(new[- ]age tech(?:nology)?|new[- ]age|tech(?:nology)?|internet|start-?ups?|consumer tech|fintech)\b", re.I)


def ipo_kind_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"kind": "after", "sme", "unsorted": the kind named} for how one kind of company's IPOs did after listing, which FinLit doesn't sort
    by; None otherwise (ipo_ask reads the rest). Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not branch_rules() or not _IPO.search(q) or _IPO_NOT.search(q) or not _IPO_AFTER.search(q) or ipo_ask(q) is not None:
        return None
    m = _IPO_KIND.search(q)
    return {"kind": "after", "sme": bool(re.search(r"\bsme\b", q, re.I)), "unsorted": m.group(1).lower()} if m else None


def _ipo_money(x: Any) -> str:
    """An issue size in crore as people write it (the coordinator, 28 Dec 2026, point 8): "₹5,200 crore", a real part kept ("₹62.5 crore")."""
    if not isinstance(x, (int, float)):
        return ""
    if not branch_rules():
        return f"₹{x:,.2f} Cr"                      # main's form, with the explained answers off
    whole = f"{x:,.2f}".rstrip("0").rstrip(".")
    return f"₹{whole} crore"


def _ipo_terms(r: Dict[str, Any]) -> str:
    bits = []
    lo, hi = r.get("priceLow"), r.get("priceHigh")
    if isinstance(hi, (int, float)):
        bits.append(f"price band ₹{lo:,.0f} to ₹{hi:,.0f}" if isinstance(lo, (int, float)) and lo != hi else f"price ₹{hi:,.0f}")
    if r.get("lotSize"):
        bits.append(f"lot {r['lotSize']} shares" + (f" (₹{r['minAmount']:,.0f} at the top of the band)" if isinstance(r.get("minAmount"), (int, float)) else ""))
    if isinstance(r.get("issueSizeCr"), (int, float)):
        parts = [f"{_ipo_money(r.get('freshCr'))} fresh issue" if isinstance(r.get("freshCr"), (int, float)) and r["freshCr"] else "",
                 f"{_ipo_money(r.get('ofsCr'))} offer for sale" if isinstance(r.get("ofsCr"), (int, float)) and r["ofsCr"] else ""]
        parts = [x for x in parts if x]
        bits.append(f"size {_ipo_money(r['issueSizeCr'])}" + (f" ({', '.join(parts)})" if parts else ""))
    return ", ".join(bits)


def ipo_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], today: Optional[Any] = None) -> List[str]:
    """The issues the question asks about, each with its dates, terms, subscription and listing figures, from FinLit's IPO record; none found or a
    read that failed said so. Pure: tested."""
    from datetime import datetime, timedelta, timezone
    if data is None:
        return ["- FinLit could not read its IPO record right now, so no issue is listed; nothing is guessed. Ask again in a few minutes."]
    d = today or datetime.now(timezone(timedelta(hours=5, minutes=30))).date()      # India's date, as the IPO record's own status is worked out
    src = "FinLit's IPO record (finlitventures.com/ipo)"
    board = "sme" if ask.get("sme") else "mainboard"
    rows = [r for r in data.get("items") or [] if isinstance(r, dict) and r.get("name")]
    if ask["kind"] == "one":
        words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", ask["name"]) if len(w) > 1]
        hits = [r for r in rows if all(w in str(r.get("name") or "").lower() for w in words)]
        hits.sort(key=lambda r: str(r.get("openDate") or ""), reverse=True)
        if not hits:
            return [f"- FinLit's IPO record holds no issue named \"{ask['name']}\"; nothing is guessed (finlitventures.com/ipo)."]
        r = hits[0]
        out = [f"- {r['name']} IPO ({r.get('board') or 'mainboard'}), {r.get('status')}: bidding {r.get('openDate')} to {r.get('closeDate')}"
               + (f", listing {r['listingDate']}" if r.get("listingDate") else "") + (f"; {_ipo_terms(r)}" if _ipo_terms(r) else "")
               + f"; from {src[:-1]}/{r.get('id')})."]
        if isinstance(r.get("subscription"), (int, float)):
            cats = [f"{k} {r[c]:,.2f} times" for k, c in (("QIB", "subQib"), ("NII", "subNii"), ("retail", "subRetail")) if isinstance(r.get(c), (int, float))]
            out.append(f"- Subscribed {r['subscription']:,.2f} times in all" + (f" ({', '.join(cats)})" if cats else "") + ", as the exchanges' bid book shows.")
        if isinstance(r.get("listingPct"), (int, float)):
            out.append(f"- Listed at ₹{r['listingPrice']:,.2f} against the issue price of ₹{r['issuePrice']:,.2f} ({r['listingPct']:+.2f}%)"
                       + (f"; latest close ₹{r['lastClose']:,.2f} on {r['lastDay']} ({r['sinceIpoPct']:+.2f}% since the issue price)"
                          if isinstance(r.get("sinceIpoPct"), (int, float)) and r.get("lastDay") else "") + ".")
        elif isinstance(r.get("gmp"), (int, float)):
            out.append(f"- The last grey-market premium recorded was ₹{r['gmp']:,.0f}: an informal, unofficial figure, not an exchange price.")
        return out
    if ask["kind"] == "soon":
        till = d + timedelta(days=6)
        pick = [r for r in rows if r.get("status") in ("open", "upcoming") and str(r.get("board") or "mainboard") == board
                and (not ask.get("week") or r.get("status") == "open" or str(r.get("openDate") or "9999") <= till.isoformat())]
        pick.sort(key=lambda r: (r.get("status") != "open", str(r.get("openDate") or "")))
        when = "open now or opening by " + f"{till.day} {till:%b %Y}" if ask.get("week") else "open now or upcoming"
        if not pick:
            return [f"- FinLit's IPO record holds no {board} IPO {when} (as of {d.day} {d:%b %Y}); nothing is guessed (finlitventures.com/ipo)."]
        out = [f"- {board.capitalize()} IPOs {when}, as of {d.day} {d:%b %Y}, from {src}:"]
        for r in pick[:IPOS_SHOWN]:
            out.append(f"- {r['name']}: {r.get('status')}, bidding {r.get('openDate')} to {r.get('closeDate')}" + (f"; {_ipo_terms(r)}" if _ipo_terms(r) else "") + ".")
        return out
    year = [r for r in rows if r.get("status") == "listed" and str(r.get("listingDate") or "")[:4] == str(d.year)
            and str(r.get("board") or "mainboard") == board and isinstance(r.get("listingPct"), (int, float))]
    if not year:
        return [(f"- FinLit doesn't sort IPOs by {ask['unsorted']}, and its" if ask.get("unsorted") else "- FinLit's")
                + f" IPO record holds no {board} IPO listed in {d.year} with its listing figures; nothing is guessed (finlitventures.com/ipo)."]
    gains = sorted(r["listingPct"] for r in year)
    mid = gains[len(gains) // 2] if len(gains) % 2 else (gains[len(gains) // 2 - 1] + gains[len(gains) // 2]) / 2
    since = [r for r in year if isinstance(r.get("sinceIpoPct"), (int, float))]
    above = sum(1 for r in since if r["sinceIpoPct"] > 0)
    unsorted = f"FinLit doesn't sort IPOs by {ask['unsorted']}; across all " if ask.get("unsorted") else ""
    out = [f"- {unsorted}{len(year)} {board} IPOs listed in {d.year} to {d.day} {d:%b %Y}, from {src}: {sum(1 for g in gains if g > 0)} listed above their "
           f"issue price and {sum(1 for g in gains if g < 0)} below; the median listing-day gain was {mid:+.2f}%"
           + (f"; at their latest close, {above} of {len(since)} were above the issue price" if since else "") + ". Past listings do not say how the next will do."]
    year.sort(key=lambda r: -(r.get("issueSizeCr") or 0))
    out.append(f"- The largest {min(IPOS_SHOWN, len(year))} by issue size:")
    for r in year[:IPOS_SHOWN]:
        out.append(f"- {r['name']} (listed {r.get('listingDate')}, {_ipo_money(r.get('issueSizeCr'))}): listing {r['listingPct']:+.2f}% on the issue price"
                   + (f", {r['sinceIpoPct']:+.2f}% at the close of {r['lastDay']}" if isinstance(r.get("sinceIpoPct"), (int, float)) and r.get("lastDay") else "") + ".")
    return out


# OWN-AI B13 (the coordinator's queue, 23 Dec 2026): ETFs with no model. "Which Nifty 50 ETF has the lowest expense ratio?" (ETF-06), "Which ETFs
# give exposure to the Nasdaq 100 from India?" (ETF-10) were "not held", though the ETF page keeps every listed ETF (price, NAV and premium,
# returns, expense ratio from AMFI's TER file, rupees traded a day). They are read from its own list route (/api/etf: a category or words, and
# a sort) and described. Tracking error is worked out on each ETF's page against its index, not here: said so, never guessed. Never which to buy.
ETF_KINDS: Tuple[Tuple[str, str, str, str], ...] = (      # (pattern, category, search words, label)
    (r"\bnifty next 50\b|\bnext 50\b|\bjunior bees\b", "next50", "", "Nifty Next 50"),
    (r"\bnifty 50\b|\bnifty fifty\b", "nifty50", "", "Nifty 50"), (r"\bsensex\b", "sensex", "", "Sensex"),
    (r"\bpsu bank\b", "psu_bank", "", "PSU bank"), (r"\bprivate bank\b", "pvt_bank", "", "Private bank"),
    (r"\bnifty bank\b|\bbank nifty\b|\bbank(?:ing)? etfs?\b", "bank", "", "Bank"),
    (r"\bmid ?cap\b", "midcap", "", "Midcap"), (r"\bsmall ?cap\b", "smallcap", "", "Smallcap"),
    (r"\bgold\b", "gold", "", "Gold"), (r"\bsilver\b", "silver", "", "Silver"), (r"\bliquid\b", "liquid", "", "Liquid / overnight"),
    (r"\bgilt\b|\bg-?sec\b", "gsec", "", "G-Sec / gilt"), (r"\bnifty it\b|\bit etfs?\b", "it", "", "IT"),
    (r"\bpharma\b|\bhealthcare\b", "health", "", "Healthcare and pharma"), (r"\bcpse\b|\bpsu etfs?\b", "psu", "", "PSU / PSE"),
    (r"\bnasdaq(?:[- ]?100)?\b", "intl", "nasdaq 100", "Nasdaq 100"), (r"\bs&p 500\b|\bs ?p 500\b", "intl", "S&P 500", "S&P 500"),
    (r"\bhang seng\b", "intl", "hang seng", "Hang Seng"), (r"\binternational\b|\bglobal\b|\bus stocks?\b|\bforeign\b", "intl", "", "International"),
)
_ETF_RANK = re.compile(r"\b(?:which|top|highest|lowest|largest|cheapest|most|list|rank\w*|give exposure|track(?:s|ing)? the|follow)\b", re.I)
_ETF_NOT = re.compile(r"\bshould\b|\bbuy\b|\binvest in\b|\bfor me\b|\bif\b|\bwould\b|\bthis etf\b|\bcompare\b|\bversus\b|\bvs\b|\bdifference\b|"
                      r"\bwhat (?:is|are) (?:an? )?\w*\s?etfs?\b|\bhow (?:does|do|can|is|are)\b|\bsovereign\b|\btaxed\b|\bbitcoin\b|\bin the world\b", re.I)
ETFS_SHOWN = 8
# ETF-10 (the coordinator, 23 Dec 2026): what each overseas ETF tracks, by its symbol, for a display name that leaves the index out
# ("MOTILAL OS N100 ETF"); and the Nasdaq Q-50 (MONQ50), a different index from the Nasdaq 100 (Learn B58), said and left out of that list.
ETF_TRACKS = {"MON100": "nasdaq 100", "MONQ50": "nasdaq q-50", "MAFANG": "nyse fang+", "MASPTOP50": "s&p 500 top 50", "HNGSNGBEES": "hang seng"}


def etf_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"category", "q", "label", "sort", "order", "years", "tracking"} for a list of ETFs on one index or kind, sorted as asked; None for advice,
    a comparison or a term, "this ETF", or no index or kind named. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not re.search(r"\betfs?\b", q, re.I) or _ETF_NOT.search(q) or not _ETF_RANK.search(q):
        return None
    hit = next(((c, w, lab) for rx, c, w, lab in ETF_KINDS if re.search(rx, q, re.I)), None)
    if not hit:
        return None
    years = next((n for n, rx in ((1, r"\b(?:1|one)[- ]years?\b|\blast year\b"), (3, r"\b(?:3|three)[- ]years?\b"), (5, r"\b(?:5|five)[- ]years?\b"))
                  if re.search(rx, q, re.I)), 0)
    if re.search(r"\bexpense ratio\b|\bcheapest\b|\blowest cost\b|\bter\b|\bcosts? least\b", q, re.I):
        sort, order = "ter", "asc"
    elif years or re.search(r"\breturns?\b|\bperform\w*\b", q, re.I):
        sort, order = {1: "ret1y", 3: "cagr3y", 5: "cagr5y"}.get(years or 1, "ret1y"), "desc"
    else:
        sort, order = "turnover", "desc"                     # the list's own order: the most traded first
    return {"category": hit[0], "q": hit[1], "label": hit[2], "sort": sort, "order": order, "years": years or 1,
            "tracking": bool(re.search(r"\btracking (?:error|difference)\b", q, re.I))}


def _etf_line(e: Dict[str, Any]) -> str:
    bits = []
    if isinstance(e.get("ter"), (int, float)):
        bits.append(f"expense ratio {e['ter']:.2f}%" + (f" (as of {e['terDate']})" if e.get("terDate") else ""))
    for k, lab in (("ret1y", "1-year return"), ("cagr3y", "3-year return"), ("cagr5y", "5-year return")):
        if isinstance(e.get(k), (int, float)):
            bits.append(f"{lab} {e[k]:+.2f}%" + (" a year" if k != "ret1y" else ""))
    if isinstance(e.get("avgTurnover"), (int, float)):
        bits.append(f"about ₹{e['avgTurnover'] / 1e7:,.2f} Cr traded a day")
    if isinstance(e.get("premium"), (int, float)) and e.get("navDate"):
        bits.append(f"price {e['premium']:+.2f}% against its NAV of {e['navDate']}")
    when = f" (prices to {e['priceDate']})" if e.get("priceDate") else ""
    return f"- {e.get('name')} ({e.get('symbol')}, {e.get('fundHouse') or 'fund house not given'}): " + ("; ".join(bits) or "no figure held yet") + when + "."


def etf_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """The ETFs on the index or kind asked, in the order asked, each with its expense ratio, returns, trading and premium, from FinLit's ETF data;
    none, or a read that failed, said so. Pure: tested."""
    if data is None:
        return ["- FinLit could not read its ETF data right now, so no ETF is listed; nothing is guessed. Ask again in a few minutes."]
    rows = [e for e in data.get("items") or [] if isinstance(e, dict) and e.get("symbol")]
    if not rows:                                             # this read gave no ETF at all: never said as "no such ETF" (ETF-10)
        return ["- FinLit's ETF list holds no ETFs in this read (the list may still be loading), so none is listed here; nothing is guessed. "
                "The full list is at finlitventures.com/etfs."]
    aside: List[str] = []
    if ask.get("q"):                                         # words within international: each ETF's name, symbol or tracked index must carry them
        words = [w for w in re.findall(r"[a-z0-9]+", ask["q"].lower().replace("&", " ")) if w not in ("s", "p")] or ["500"]

        def says(e: Dict[str, Any]) -> str:
            return f"{e.get('name') or ''} {e.get('symbol')} {ETF_TRACKS.get(str(e.get('symbol')), '')}".lower()
        gave = len(rows)
        if "nasdaq" in words:                                # the Nasdaq Q-50 is another index (Learn B58): said, not listed
            aside = [f"- {e.get('name')} ({e['symbol']}) tracks the Nasdaq Q-50, a different index from the Nasdaq 100; it is left out."
                     for e in rows if re.search(r"\bq[- ]?50\b", says(e)) or e.get("symbol") == "MONQ50"]
            rows = [e for e in rows if not (re.search(r"\bq[- ]?50\b", says(e)) or e.get("symbol") == "MONQ50")]
        rows = [e for e in rows if all(w in says(e) for w in words)]
        if not rows:
            return [f"- FinLit's ETF list holds no ETF named for the {ask['label']} among the {gave} it gave in this group (names and symbols "
                    "checked); nothing is guessed (finlitventures.com/etfs)."] + aside
    by = {"ter": "lowest expense ratio first", "turnover": "most traded first"}.get(ask["sort"], f"highest {ask['years']}-year return first")
    out = [f"- {ask['label']} ETFs listed in India, {by}, from FinLit's ETF data (exchange prices, AMFI NAVs and expense ratios"
           + (f", as of {data['asOf']}" if data.get("asOf") else "") + "). Past returns do not say what an ETF will do; this is a list, not a "
           "recommendation (finlitventures.com/etfs):"]
    out += [_etf_line(e) for e in rows[:ETFS_SHOWN]]
    out += aside
    if ask.get("tracking"):
        out.append(f"- Tracking error against the index is worked out on each ETF's own page (for example finlitventures.com/etfs/{rows[0]['symbol']}) "
                   "and at finlitventures.com/etfs/compare-index-funds; it is not worked out here, and nothing is guessed.")
    return out


async def etf_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The list route read for etf_ask's answer, then etf_lines. A failed read is said, never guessed."""
    params: Dict[str, Any] = {"category": ask["category"], "sort": ask["sort"], "order": ask["order"], "limit": 40 if ask.get("q") else ETFS_SHOWN}
    try:
        data = await gw.json("/api/etf", params, subject="ETFs")
    except Exception:
        data = None
    return etf_lines(ask, data if isinstance(data, dict) else None)


# OWN-AI B14 (the coordinator's queue, 23 Dec 2026): what a company said, quoted from its own documents with no model. "What did management say
# about demand on the last earnings call?" (COM-29), "What is the company's capex plan ... ?" (COM-17), "What guidance did management give for
# revenue and margins?" (EST-16), "What does the company's BRSR report disclose on water, waste and employees?" (ESG-02) were "not held" for one
# company, though FinLit keeps its filings, presentations, call transcripts and annual reports, every page searchable. They are found by FinLit's
# own search (Postgres keywords, and FinLit's own question vector where the server has it; never an outside service, never a reranker), narrowed
# to that one company (never another), and quoted as filed with document, date and page. Nothing is added, summed up or judged.
DOC_TOPICS: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (     # (pattern, label, words a quoted passage must carry one of)
    (r"\bdemand\b", "demand", ("demand",)),
    (r"\bguidance\b|\bguided?\b|\boutlook\b", "guidance and outlook", ("guidance", "guide", "outlook", "expect", "target")),
    (r"\bcapex\b|\bcapital expenditure\b|\bexpansion plans?\b|\bcapacity (?:addition|expansion)\b", "capex",
     ("capex", "capital expenditure", "expansion", "capacity")),
    (r"\border ?book\b|\border inflows?\b|\border pipeline\b", "the order book", ("order book", "orderbook", "order inflow", "orders")),
    (r"\bmargins?\b", "margins", ("margin",)), (r"\bdebt reduction\b|\bdeleverag\w*\b|\bdebt repayment\b", "debt reduction",
                                                ("debt", "deleverag", "repay")),
    (r"\bbrsr\b|\bwater\b|\bwaste\b|\bemissions?\b", "its BRSR disclosures", ("water", "waste", "emission", "employee", "brsr")),
)
# the company's own voice: "say" alone is not it ("What do high-frequency indicators say about demand?", ECO-17; "What does TSMC's monthly
# revenue say about AI demand?", CTY-TW-03: on a company page those are not that company's words)
_DOC_SAID = re.compile(r"\bmanagement\b|\bthe company\b|\bcompany's\b|\b(?:ceo|cfo|chairman|promoters?)\b|\bcommentary\b|\bguidance\b|"
                       r"\bguided\b|\bcon-?call\b|\bearnings call\b|\bcall\b|\btranscript\b|\bannual report\b|\bpresentation\b|"
                       r"\bplans?\b|\bdisclos\w*\b|\bbrsr\b", re.I)
_DOC_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\btarget price\b|\bfair value\b|\bundervalued\b|\bovervalued\b|\bred flags?\b|\banalysts?\b|"
                      r"\bconsensus\b|\bforecast\b|\bif\b|\bwould\b|\bcompare\w*\b|\bversus\b|\bvs\b|\bpeers?\b|\bnvidia\b", re.I)
DOC_SHOWN = 3
DOC_EXCERPT = 340


def doc_ask(question: str, who: Sequence[str]) -> Optional[Dict[str, Any]]:
    """{"symbol", "label", "words"} for what one company said or disclosed on a topic (demand, guidance, capex, order book, margins, debt
    reduction, BRSR), to be quoted from its own documents; None for no company or two, advice, a verdict, analysts' views or a comparison.
    Pure: tested."""
    syms = list(dict.fromkeys(str(x).upper() for x in who if x))
    q = " ".join((question or "")[:300].split())
    if len(syms) != 1 or _DOC_NOT.search(q) or not _DOC_SAID.search(q):
        return None
    hit = next(((lab, words) for rx, lab, words in DOC_TOPICS if re.search(rx, q, re.I)), None)
    if not hit:
        return None
    return {"symbol": syms[0], "label": hit[0], "words": list(hit[1])}


def _quote(text: str, words: Sequence[str]) -> str:
    """The stretch of a page from the start of the sentence holding the first of the topic's words, as one line: whitespace collapsed, tags,
    angle brackets and backticks dropped (a filing's text never becomes markup), at most DOC_EXCERPT characters, cut at word ends. Pure: tested."""
    t = re.sub(r"[<>`]", "", re.sub(r"<[^<>]{0,80}>", " ", " ".join(str(text or "").split())))     # tags out whole, then stray brackets
    t = " ".join(t.split())
    low = t.lower()
    at = min((low.find(w) for w in words if low.find(w) >= 0), default=-1)
    if at < 0:
        return ""
    sentence = max(t.rfind(". ", 0, at), t.rfind("? ", 0, at), t.rfind("! ", 0, at))
    whole = sentence >= 0 and at - sentence <= DOC_EXCERPT // 2
    if whole:
        start = sentence + 2                                 # the sentence holding the word, from its start (no "…" before a whole sentence)
    else:
        start = max(0, at - DOC_EXCERPT // 3)
        start = t.rfind(" ", 0, start) + 1 if start else 0
    end = min(len(t), start + DOC_EXCERPT)
    end = t.find(" ", end) if end < len(t) and t.find(" ", end) > 0 else len(t)
    return ("…" if start and not whole else "") + t[start:end].strip() + ("…" if end < len(t) else "")


def doc_lines(ask: Dict[str, Any], got: Optional[Dict[str, Any]], narrowed: Optional[Dict[str, Any]] = None) -> List[str]:
    """The company's own words on the topic: up to DOC_SHOWN pages, each quoted as filed with its document, date and page; a widened search said
    so; none, or a read that failed, said so. Pure: tested."""
    sym, lab = ask["symbol"], ask["label"]
    if got is None:
        return ["- FinLit could not read its kept documents right now, so nothing is quoted; nothing is guessed. Ask again in a few minutes."]
    out: List[str] = []
    for p in (got.get("pages") or []):
        if not isinstance(p, dict) or str(p.get("symbol") or "").upper() != sym:
            continue                                         # never another company's page
        q = _quote(str(p.get("text") or ""), ask["words"])
        if not q:
            continue                                         # a page found without the topic's words is not quoted
        doc = str(p.get("title") or p.get("document") or "document").strip()
        link = str(p.get("link") or "")
        out.append(f"- \"{q}\" ({doc}, filed {p.get('filed') or 'date not given'}, p.{p.get('page')}"
                   + (f"; {link}" if link.startswith("https://") else "") + ").")
        if len(out) >= DOC_SHOWN:
            break
    if not out:
        return [f"- FinLit's kept documents of {sym} hold no passage on {lab}; nothing is guessed (finlitventures.com/documents)."]
    head = [f"- What {sym} itself said on {lab}, quoted as filed from its own documents (found by FinLit's own search; nothing added, summed up or "
            "judged; finlitventures.com/documents):"]
    widened = list((narrowed or {}).get("widened") or [])
    if widened:
        asked = " and ".join({"period": "the period asked", "document": "the kind of document asked"}.get(w, w) for w in widened)
        head.append(f"- Nothing matched within {asked}, so these passages come from other documents of {sym}, each with its own date.")
    return head + out


async def doc_read(gw: Any, ask: Dict[str, Any], question: str) -> List[str]:
    """The company's kept pages for the question, by FinLit's own search only (no outside key, no reranker), then doc_lines."""
    from . import docstore, passages
    store = docstore.store_of(gw)
    if store is None:
        return doc_lines(ask, None)
    try:
        got, narrowed = await passages.funnel_search(store, question[:300], {"symbol": ask["symbol"]}, key="", k=6, rerank_key="")
    except Exception:
        return doc_lines(ask, None)
    return doc_lines(ask, got, narrowed)


# OWN-AI B15 (the coordinator's queue, 23 Dec 2026): world drivers and the brief with no model. "How will the monsoon affect food inflation and
# rural demand?" (CMD-17), "What does the new US tariff announcement mean for Indian exporters?" (NEW-08) and "What moved global markets
# overnight?" (NEW-02) were "not held", though the Global Desk keeps a reviewed driver library (each driver's channel rules: "When <driver> ...,
# companies in <industry> tend to ...", with why, strength and sources) and builds the pre-open brief and evening wrap from FinLit's own
# figures. They are read from the desk's own routes and described: an exposure map, never a forecast or a call on how India opens.
WORLD_DRIVERS: Tuple[Tuple[str, str], ...] = (     # (pattern, driver code), the first match wins
    (r"\bmonsoon\b|\brainfall\b|\bimd\b", "monsoon"), (r"\bcbam\b", "eu-cbam"), (r"\bopec\b", "opec"),
    (r"\b(?:us|u\.s\.|american|trump'?s?|united states)\b[^.?]{0,40}\btariffs?\b|\btariffs?\b[^.?]{0,40}\b(?:us|u\.s\.|america|united states)\b", "us-tariffs"),
    (r"\bcrude\b|\boil prices?\b|\bbrent\b", "crude-oil"), (r"\b(?:us )?fed\b|\bfederal reserve\b|\bfomc\b", "us-fed"),
    (r"\b(?:us|treasury) (?:bond )?yields?\b", "us-yields"), (r"\bdollar index\b|\bdxy\b|\bstrong dollar\b|\bthe dollar\b", "broad-dollar"),
    (r"\brupee\b", "rupee"), (r"\bfpi\b|\bfii\b|\bforeign (?:portfolio )?(?:investor )?flows\b", "fpi-flows"),
    (r"\brbi (?:policy|repo|rate)\b|\brepo rate\b", "rbi-policy"), (r"\bunion budget\b", "union-budget"),
    (r"\bred sea\b|\bhormuz\b|\bshipping (?:routes?|disruption)\b", "shipping-chokepoints"), (r"\busfda\b", "usfda"),
    (r"\bchina(?:'s)? steel\b|\bsteel dumping\b", "china-steel"), (r"\bpalm oil\b|\bedible oils?\b", "palm-oil"),
    (r"\blng\b|\bnatural gas\b", "gas-lng"), (r"\bcopper\b|\baluminium\b|\baluminum\b|\bbase metals?\b", "base-metals"),
    (r"\bgold prices?\b|\bprice of gold\b", "gold"), (r"\bai capex\b", "ai-capex"),
)
_WORLD_IMPACT = re.compile(r"\baffect\w*\b|\bimpact\w*\b|\bmeans? for\b|\bhit\b|\bhurt\w*\b|\bhelp\w*\b|\bbenefit\w*\b|\bexpos\w*\b|"
                           r"\bwhich (?:sectors|industries|companies)\b|\bwho (?:gains|loses)\b", re.I)
# a sized move ("a $10 rise in crude", "a 25% tariff") asks for a sum the library does not do
_WORLD_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bif\b|\bwould\b|\bforecast\b|\bpredict\w*\b|\btarget\b|\bhow much\b|"
                        r"[$₹]\s?\d|\d\s?%|\bper ?cent\b", re.I)
_BRIEF_ASK = re.compile(r"\bovernight\b|\bpre-?open\b|\bglobal cues\b|\bevening wrap\b|\bwhat moved (?:the )?(?:global |world )?markets?\b|"
                        r"\bhow did (?:india|the (?:indian )?market|the nifty(?: 50)?) close\b", re.I)
WORLD_RULES_SHOWN = 8


def world_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"kind": "driver", "code"} for how one world driver reaches Indian companies, or {"kind": "brief", "edition"} for the pre-open brief or
    evening wrap; None for two drivers, no impact asked, advice, a hypothetical or a forecast. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if _WORLD_NOT.search(q):
        return None
    if _BRIEF_ASK.search(q):
        evening = bool(re.search(r"\bevening\b|\bwrap\b|\bclose\b|\bclosed\b", q, re.I))
        return {"kind": "brief", "edition": "evening" if evening else "morning"}
    hits = [(m.start(), c) for rx, c in WORLD_DRIVERS for m in [re.search(rx, q, re.I)] if m]
    codes = list(dict.fromkeys(c for _, c in hits))
    verb = _WORLD_IMPACT.search(q)
    which = bool(verb and verb.group(0).lower().startswith(("which", "who")))     # "Which sectors does a strong dollar hurt?": no order
    if len(codes) != 1 or not verb or (not which and min(at for at, _ in hits) > verb.start()):
        return None                                      # the driver is what acts ("the monsoon affect ..."), not what is acted on ("affect the rupee")
    return {"kind": "driver", "code": codes[0], "words": [w for w in re.findall(r"[a-z]{4,}", q.lower())
                                                          if w not in ("will", "what", "does", "affect", "impact", "mean", "with", "from",
                                                                       "that", "this", "indian", "india", "companies", "sectors")]}


DESK_UNHELD = ("a pre-open brief or evening wrap", "how this world driver reaches Indian companies", "the economic releases and meetings due",
               "the central banks' meeting dates and decisions", "the release dates and readings of", "the latest world news stories")


def desk_closed_line(what: str, old: str) -> str:
    """While the world_desk switch is off (members cannot open the desk, its story pages, drivers or calendar), a reply with the explained
    answers on says what FinLit doesn't hold, and never links those pages or says the desk is not open (the coordinator, 27 Dec 2026, 19:48 and
    20:29); with them off, `old`, the line members see today. Pure apart from the switch: tested."""
    assert what.startswith(DESK_UNHELD), what          # each one is in DESK_UNHELD, so _NOT_HELD_LINE leaves it uncounted, as before
    from .explain import on
    return f"- FinLit doesn't hold {what}." if on() else old


def world_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], why: str = "") -> List[str]:
    """One driver's card (what it is, its reading, its channel rules: the ones the question's words name first, strong links before indirect
    ones) or the brief's headlines, each with its source; the desk closed, nothing stored or a failed read said so. Pure: tested."""
    from .world import CLOSED
    if why.startswith(CLOSED):
        return [desk_closed_line("a pre-open brief or evening wrap" if ask["kind"] == "brief" else "how this world driver reaches Indian companies",
                                 f"- {why} (finlitventures.com/world)")]
    if data is None:
        return ["- FinLit could not read its Global Desk right now, so nothing is given; nothing is guessed. Ask again in a few minutes."]
    if ask["kind"] == "brief":
        heads = [h for h in data.get("headlines") or [] if isinstance(h, dict) and h.get("text")]
        if data.get("empty") or not heads:
            return [f"- FinLit's Global Desk holds no {('evening wrap' if ask['edition'] == 'evening' else 'pre-open brief')} yet; nothing is "
                    "guessed (finlitventures.com/world/brief)."]
        name = data.get("editionName") or ("Evening wrap" if data.get("edition") == "evening" else "Pre-open brief")
        out = [f"- FinLit's {name} for {data.get('day')}, built from FinLit's own figures ({data.get('label') or 'automated'}); it describes what "
               "happened, not how India will open or trade (finlitventures.com/world/brief):"]
        for h in heads[:10]:
            src = f" ({h['source']})" if h.get("source") else ""
            out.append(f"- {h.get('title')}: {str(h['text']).rstrip('.')}.{src}" if h.get("title") else f"- {str(h['text']).rstrip('.')}.{src}")
        return out
    d = data.get("driver") if isinstance(data.get("driver"), dict) else None
    if not d:
        return [f"- FinLit's driver library holds no driver \"{ask['code']}\"; nothing is guessed (finlitventures.com/world/drivers)."]
    rules = []
    for ch in d.get("channels") or []:
        for r in ch.get("rules") or []:
            if isinstance(r, dict) and r.get("line"):
                rules.append((ch.get("name") or "", r))
    words = ask.get("words") or []

    def named(r: Dict[str, Any]) -> bool:
        text = " ".join(str(r.get(k) or "") for k in ("name", "sector", "industry", "macroSector")).lower()
        return any(w in text for w in words)
    rules.sort(key=lambda cr: (not named(cr[1]), {"strong": 0, "moderate": 1, "weak": 2}.get(str(cr[1].get("strength")), 3)))
    when = f", reviewed by {d['reviewedBy']} on {str(d.get('reviewedAt') or '')[:10]}" if d.get("reviewedBy") else ""
    out = [f"- How {d.get('name')} reaches Indian companies, from FinLit's driver library{when}: channel rules, an exposure map, not a forecast "
           f"(finlitventures.com/world/drivers/{d.get('code')}):"]
    if d.get("what"):
        out.append(f"- What it is: {str(d['what']).rstrip('.')}.")
    rd = d.get("reading") if isinstance(d.get("reading"), dict) else None
    if rd and isinstance(rd.get("latest"), (int, float)):
        out.append(f"- Latest reading: {rd['latest']:,g} {rd.get('unit') or ''}".rstrip() + (f" ({rd['source']})" if rd.get("source") else "") + ".")
    for ch, r in rules[:WORLD_RULES_SHOWN]:
        tag = ", ".join(x for x in (r.get("effectLabel"), r.get("strengthLabel")) if x)
        out.append(f"- {str(r['line']).rstrip('.')}" + (f" ({tag}; {ch})" if tag else "") + (f": {str(r['why']).rstrip('.')}" if r.get("why") else "") + ".")
    if d.get("note"):
        out.append(f"- Note from the library: {str(d['note']).rstrip('.')}.")
    srcs = [f"{x.get('title')} ({x.get('publisher')})" for x in d.get("sources") or [] if isinstance(x, dict) and x.get("title")][:3]
    if srcs:
        out.append("- Sources: " + "; ".join(srcs) + ".")
    return out


async def world_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The desk route for world_ask's answer, then world_lines; the desk closed is said as the desk says it, a failed read is never guessed."""
    path, params = (("/api/world/brief", {"edition": ask["edition"]}) if ask["kind"] == "brief" else (f"/api/world/drivers/{ask['code']}", None))
    try:
        data = await gw.json(path, params, subject="The Global Desk")
    except Exception as e:                                   # a 403 "desk closed" comes as the gateway's error, in the desk's words
        return world_lines(ask, None, str(e))
    return world_lines(ask, data if isinstance(data, dict) else None)


# OWN-AI B16 (the coordinator's queue, 23 Dec 2026): world market levels with no model. "What is India's 10-year government bond yield today?"
# (BND-01), "Is the US yield curve inverted now? What is the 2-year vs 10-year spread?" (BND-03), "What is the Brent crude price today, and why
# did it move?" (CMD-01), "What drives the gold-silver ratio, and where is it now?" (CMD-11) and "What is the price of Bitcoin now?" (ALT-07)
# were "not held", though the Global Desk's market screen (/api/world/markets, public) keeps each tile's level, its 1-day, 1-week and 1-month
# moves, source, delay and as-of. The rupee and India's economy figures stay with the India economy card (ask/cards.py economy_ask), which runs
# first; gold in rupees per 10 grams is not a tile (FinLit's is US$ an ounce, before Indian duty), so it is not worked out.
MARKET_TILES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (     # (pattern, tile keys), the first match wins
    (r"\byield curve\b|\b2[- ]?year\b[^?]{0,20}\b10[- ]?year\b[^?]{0,10}\bspread\b|\b10[- ]?year\b[^?]{0,20}\b2[- ]?year\b[^?]{0,10}\bspread\b",
     ("us2y", "us10y")),
    (r"\bgold[- /]silver ratio\b", ("gold", "silver")),
    (r"\bindia(?:'s|n)? (?:10|ten)[- ]?year\b|\b(?:10|ten)[- ]?year (?:indian |india )?(?:government bond|g-?sec|gilt)s? yield\b|\bg-?sec yield\b",
     ("in10y",)),
    (r"\b(?:us|u\.s\.|american|treasury) (?:10|ten)[- ]?year\b|\b(?:10|ten)[- ]?year (?:us |u\.s\. )?treasury\b", ("us10y",)),
    (r"\b(?:us|u\.s\.|treasury) (?:2|two)[- ]?year\b", ("us2y",)),
    (r"\bbrent\b", ("brent",)), (r"\bwti\b", ("wti",)), (r"\bbitcoin\b|\bbtc\b", ("btc",)), (r"\bether(?:eum)?\b", ("eth",)),
    (r"\bsilver\b", ("silver",)), (r"\bgold\b", ("gold",)), (r"\bcopper\b", ("copper",)), (r"\b(?:us )?dollar index\b|\bdxy\b", ("dxy_ice",)),
    (r"(?<!india )(?<!indian )\b(?:us |cboe )?vix\b", ("usvix",)), (r"\bgift nifty\b", ("giftnifty",)), (r"\bhenry hub\b|\bnatural gas price\b", ("natgas",)),
)
_MARKET_NOW = re.compile(r"\bnow\b|\btoday\b|\bcurrent(?:ly)?\b|\blatest\b|\bwhere is\b|\bwhere does\b|\bat the moment\b|\bright now\b|\binverted\b|"
                         r"\bspread\b|\bwhat is the (?:price|level|yield|rate) of\b|\bhow much is\b|\bthis week\b", re.I)   # BND-02: the week's move (w1)
_MARKET_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bwould\b|\bif\b|\bforecast\b|\bpredict\w*\b|\btarget\b|\bexpect\w*\b|\bnext\b|"
                         r"\brupees?\b|₹|\binr\b|\bper 10 ?g|\b10 grams?\b|\bmcx\b|\bsgb\b|\bfund\b|\betf\b|\bstocks?\b|\bshares?\b|\bvs\.? (?:equit|stock|nifty)",
                         re.I)
_MARKET_WHY = re.compile(r"\bwhy\b|\bwhat (?:drives|drove|moved|moves)\b|\bwhat is driving\b|\breason\b", re.I)


def market_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"keys": tile keys, "kind": "level" | "spread" | "ratio", "why": the cause is asked too} for where one world market stands now; None
    for advice, a forecast, a rupee price, a fund or a stock, two markets the screen does not pair, or no "now". Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not q or _MARKET_NOT.search(q) or not _MARKET_NOW.search(q):
        return None
    hits = [keys for rx, keys in MARKET_TILES if re.search(rx, q, re.I)]
    if not hits:
        return None
    keys = hits[0]
    if len(keys) == 1 and any(h != keys and not set(h) & set(keys) for h in hits[1:]):
        return None                                      # "gold and Bitcoin": two levels at once is left to the written answer
    kind = "spread" if keys == ("us2y", "us10y") else ("ratio" if keys == ("gold", "silver") else "level")
    return {"keys": list(keys), "kind": kind, "why": bool(_MARKET_WHY.search(q))}


def _ist_of(t: Dict[str, Any]) -> str:
    """A tile's as-of as a member reads it: a day, or a day and time in IST."""
    at = str(t.get("asOf") or "")
    if t.get("asOfKind") == "time" and at:
        try:
            when = datetime.fromisoformat(at).astimezone(_dt.timezone(_dt.timedelta(hours=5, minutes=30)))
            return f"{when.day} {when:%b %Y}, {when:%H:%M} IST"
        except ValueError:
            return at
    try:
        d = _dt.date.fromisoformat(at[:10])
        return f"{d.day} {d:%b %Y}"
    except ValueError:
        return at


def _level(v: float, unit: str) -> str:
    if unit == "%":
        return f"{v:.2f}%"
    if unit.startswith("US$"):
        rest = unit[3:].lstrip("/")
        return f"US${v:,.2f}" + (f" a {'barrel' if rest == 'bbl' else ('troy ounce' if rest == 'oz' else ('pound' if rest == 'lb' else rest))}" if rest else "")
    return f"{v:,.2f}" + (f" {unit}" if unit else "")


def _move(v: Any, unit: str) -> Optional[str]:
    if not isinstance(v, (int, float)):
        return None
    return f"{v:+.2f} percentage points" if unit == "%" else f"{v:+.2f}%"


def _tile_line(t: Dict[str, Any]) -> str:
    unit = str(t.get("unit") or "")
    if not isinstance(t.get("value"), (int, float)):
        return (f"- FinLit's market screen holds no current {t.get('label') or t.get('key')} figure"
                + (f": {str(t['why']).rstrip('.')}" if t.get("why") else "") + "; nothing is guessed (finlitventures.com/world/markets).")
    src = ", ".join(x for x in (str(t.get("source") or ""), f"as of {_ist_of(t)}" if t.get("asOf") else "", str(t.get("delay") or "").lower(),
                                "market closed" if t.get("state") == "closed" else "") if x)
    mv = [f"{name} {m}" for name, m in (("1 day", _move(t.get("d1"), unit)), ("1 week", _move(t.get("w1"), unit)), ("1 month", _move(t.get("m1"), unit))) if m]
    return f"- {t.get('label')}: {_level(float(t['value']), unit)} ({src})" + (f"; moves: {', '.join(mv)}" if mv else "") + "."


def market_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """The tiles market_ask names, each with its source, delay, as-of and moves; for the yield curve, the 10-year minus the 2-year (a negative
    gap is what "inverted" means); for the gold-silver ratio, gold's price over silver's, both from the same screen. What moved a price is not
    on a tile, so it is said as not held. Pure: tested."""
    if not isinstance(data, dict) or not isinstance(data.get("tiles"), list):
        return ["- FinLit could not read its world market screen right now, so no figure is given; nothing is guessed. Ask again in a few minutes."]
    by = {t.get("key"): t for t in data["tiles"] if isinstance(t, dict)}
    tiles = [by.get(k) or {"key": k, "label": k, "value": None} for k in ask["keys"]]
    out = [f"- Where it stands, from FinLit's world market screen (finlitventures.com/world/markets); it describes the latest figures, not where "
           "they go next:"]
    out += [_tile_line(t) for t in tiles]
    vals = [t.get("value") for t in tiles]
    if ask["kind"] != "level" and all(isinstance(v, (int, float)) for v in vals):
        if ask["kind"] == "spread":
            gap = round(float(vals[1]) - float(vals[0]), 2)
            out.append(f"- The US 10-year yield minus the 2-year: {gap:+.2f} percentage points. A negative gap is what an inverted curve means; on "
                       f"these figures the curve is {'inverted' if gap < 0 else ('flat' if gap == 0 else 'not inverted')}.")
        else:
            out.append(f"- The gold-silver ratio: {float(vals[0]) / float(vals[1]):,.1f}, the ounces of silver one ounce of gold's price buys "
                       "(gold's price over silver's, both from the tiles above).")
    if ask.get("why"):
        from .explain import on as explained
        held = next((k for k, t in enumerate(tiles, start=1) if isinstance(t.get("value"), (int, float))), None)
        if explained() and held is not None:   # CMD-01 (the coordinator, 28 Dec 2026, point 7): line one says the cause is not held; the desk
            out[held] = out[held].rstrip(".") + "; FinLit doesn't hold why it moved."    # (world_desk off, as desk_closed_line) is never named
        else:
            out.append("- What drives or moved it: FinLit's market screen gives the figures and their moves, not their causes; nothing is guessed. The Global Desk's "
                       "stories are at finlitventures.com/world.")
    return out


def brent_tile(data: Optional[Dict[str, Any]], macro_data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The world screen with its Brent tile taken from FinLit's macro page (/api/macro "brent": the EIA daily price and its date) when the
    screen holds no Brent figure (the coordinator, 28 Dec 2026, point 3, ruling 6: CMD-01); the screen as it was otherwise. Pure: tested."""
    b = (macro_data or {}).get("brent") if isinstance(macro_data, dict) else None
    b = dict(b) if isinstance(b, dict) and isinstance(b.get("value"), (int, float)) and len(str(b.get("date") or "")) == 10 else None
    series = ((((macro_data or {}).get("series") or {}).get("brent_d") or {}).get("points") or []) if isinstance(macro_data, dict) else []
    days = []
    for p in series:                         # the coordinator, 28 Dec 2026: brent_d's newest point, never an older figure beside it
        d, v = (p.get("d") or p.get("date"), p.get("v", p.get("value"))) if isinstance(p, dict) else (p[0], p[1]) if isinstance(p, (list, tuple)) and len(p) == 2 else (None, None)
        if len(str(d or "")) >= 10 and isinstance(v, (int, float)):
            days.append((str(d)[:10], float(v)))
    if days and (b is None or max(days)[0] > str(b["date"])):
        b = {"date": max(days)[0], "value": max(days)[1]}
    if b is None:
        return data
    tiles = [t for t in ((data or {}).get("tiles") or []) if isinstance(t, dict)] if isinstance(data, dict) else []
    if any(t.get("key") == "brent" and isinstance(t.get("value"), (int, float)) for t in tiles):
        return data
    tile = {"key": "brent", "label": "Brent crude", "unit": "US$/bbl", "value": float(b["value"]), "asOf": str(b["date"]),
            "source": "EIA daily spot price, from FinLit's macro page (finlitventures.com/macro)"}
    return {**(data if isinstance(data, dict) else {}), "tiles": [t for t in tiles if t.get("key") != "brent"] + [tile]}


async def market_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The public world market screen, then market_lines; Brent from the macro page when the screen holds none; a failed read is said, never
    guessed."""
    try:
        data = await gw.json("/api/world/markets", None, subject="FinLit's world market screen")
    except Exception:
        data = None
    if "brent" in ask["keys"] and branch_rules():
        try:
            data = brent_tile(data if isinstance(data, dict) else None, await gw.json("/api/macro", None, subject="FinLit's macro page"))
        except Exception:   # nosec B110 - the screen's own answer stands
            pass
    return market_lines(ask, data if isinstance(data, dict) else None)


# OWN-AI single (the coordinator's queue, 23 Dec 2026): "What is the promoter holding, and how much of it is pledged?" (COM-30) on a company's
# page was "not held" with no model, though FinLit keeps each company's ownership insights (/api/stocks/<SYM>/ownership-insights: the quarterly
# shareholding table with 1-year changes, and the promoter pledge from the filing's ownership structure, docs/OWNERSHIP.md). Read for one
# company and described with its quarter; never a verdict on the holders. A change across an index's companies stays with ownership_ask's screen.
_HOLD_ASK = re.compile(r"\bpromoters?(?:'s?)? (?:holding|stake|shareholding|share|ownership)\b|\bpledg\w*\b|\bshareholding pattern\b|"
                       r"\bwho owns\b|\bownership (?:pattern|structure|break-?up)\b|\b(?:fii|fpi|dii|foreign|institutional|retail) (?:holding|stake|ownership)\b",
                       re.I)
_HOLD_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bwould\b|\bif\b|\bforecast\b|\bpredict\w*\b|\brules?\b|\bminimum public\b|"
                       r"\bregulation\w*\b|\bsebi\b|\bwhy\b|\bcompare\w*\b|\bversus\b|\bvs\.?\b|\bpeers?\b|\bscreen\w*\b|\bwhich (?:stocks|companies)\b|"
                       r"\bframework\b|\bmargins?\b|\bmechanism\b|\bexplain\b|\bhow (?:does|do|is) [^?]{0,30}\bwork|\bwhat (?:does|is) (?:a |an )?(?:pledg\w*|promoter)", re.I)


def holders_ask(question: str, who: Sequence[str]) -> Optional[Dict[str, Any]]:
    """{"symbol", "pledge"} for who owns one company now (its shareholding pattern, the promoters' stake, their pledge); None for no company or
    two, the rules (REG-08), a reason, a comparison, a screen across an index or advice. Pure: tested."""
    syms = list(dict.fromkeys(str(x).upper() for x in who if x))
    q = " ".join((question or "")[:300].split())
    if len(syms) != 1 or _HOLD_NOT.search(q) or not _HOLD_ASK.search(q) or ownership_ask(q):
        return None
    return {"symbol": syms[0], "pledge": bool(re.search(r"\bpledg", q, re.I))}


def _pts_of(v: Any) -> str:
    return "" if not isinstance(v, (int, float)) else ("no change" if v == 0 else f"{v:+.2f} percentage points")


def holders_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """The company's shareholding by holder for its latest quarter, each with its change over a year, then the share of the promoters' shares
    pledged (or why it is not on file). Pure: tested."""
    sym = ask["symbol"]
    link = f"finlitventures.com/stocks/{sym}#ownership"
    rows = [r for r in (data or {}).get("table") or [] if isinstance(r, dict) and isinstance(r.get("now"), (int, float))]
    if not rows:
        return [f"- FinLit's ownership records hold no shareholding pattern for {sym}; nothing is guessed ({link})."]
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}     # type: ignore[union-attr]
    when = data.get("as_of") or facts.get("as_of")                                 # type: ignore[union-attr]
    ago = facts.get("compared_with")
    out = [f"- Who owns {sym}, from its shareholding filing for the quarter to {when} (FinLit's ownership records, {link}); changes are against "
           f"{ago or 'a year earlier'}:"]
    for r in rows:
        ch = _pts_of(r.get("change_1y"))
        out.append(f"- {r.get('label')}: {float(r['now']):.2f}% of shares" + (f" ({ch} in a year)" if ch else "") + ".")
    pl = facts.get("promoter_pledged_pct")
    prem = data.get("premium") if isinstance(data.get("premium"), dict) else {}   # type: ignore[union-attr]
    if isinstance(pl, (int, float)):
        note = f"; {str(prem['note']).rstrip('.')}" if prem.get("note") else ""
        out.append(f"- Pledged: {pl:.2f}% of the promoters' shares are pledged as loan collateral, from the filing's ownership structure{note}.")
    elif ask.get("pledge"):
        why = str(prem.get("reason") or "the pledge figure is not in FinLit's records for this company").rstrip(".")
        out.append(f"- Pledged: FinLit's ownership records hold no promoter pledge figure for {sym} ({why}); nothing is guessed.")
    return out


async def holders_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The company's ownership insights, then holders_lines; none kept or a failed read is said, never guessed."""
    try:
        data = await gw.json(f"/api/stocks/{ask['symbol']}/ownership-insights", None, subject="FinLit's ownership records")
    except Exception:
        data = None
    return holders_lines(ask, data if isinstance(data, dict) else None)


# OWN-AI single (the coordinator's queue, 23 Dec 2026): "Which Nifty companies report results this week?" (NEW-13) was "not held" with no model
# (the page card sends many companies' dates to the results calendar's own page), though FinLit's results calendar (/api/results/quarter,
# status due, an index and a date range) holds each company's announced results date. Listed by day, with the calendar's own caveat.
_CAL_ASK = re.compile(r"\b(?:report|reports|reporting|announce|announces|announcing|declare|declares|declaring|release|releases)\b[^?]{0,30}\bresults?\b|"
                      r"\bresults? (?:are )?(?:due|calendar|dates?)\b|\bdue to (?:report|announce|declare)\b", re.I)
_CAL_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill (?:beat|miss)\b|\bexpect\w*\b|\bestimates?\b|\bforecast\b|\bpreview\b|\bhow (?:did|were)\b|"
                      r"\bdeclared\b|\blast\b|\bwhy\b", re.I)
_CAL_INDEX = ((r"\bnifty ?500\b", "NIFTY500", "Nifty 500"), (r"\bnifty ?100\b", "NIFTY100", "Nifty 100"),
              (r"\bnifty(?: ?50)?\b|\bsensex\b|\blargest companies\b", "NIFTY50", "Nifty 50"))
CAL_SHOWN = 40


def calendar_ask(question: str, today: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    """{"from", "to", "when", "index", "label"} for which companies are due to report results in a window (today, tomorrow, this week, next week,
    the coming days), optionally within the Nifty 50, 100 or 500; None for one company, a past window, a preview or a forecast. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _CAL_ASK.search(q) or _CAL_NOT.search(q) or not re.search(r"\bcompanies\b|\bwhich\b|\bwho\b|\bstocks\b|\bcalendar\b", q, re.I):
        return None
    day = today or _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).date()
    if re.search(r"\bnext week\b", q, re.I):
        start = day + _dt.timedelta(days=7 - day.weekday())
        lo, hi, when = start, start + _dt.timedelta(days=6), "next week"
    elif re.search(r"\bthis week\b", q, re.I):
        lo, hi, when = day, day + _dt.timedelta(days=6 - day.weekday()), "this week"
    elif re.search(r"\btomorrow\b", q, re.I):
        lo = hi = day + _dt.timedelta(days=1)
        when = "tomorrow"
    elif re.search(r"\btoday\b", q, re.I):
        lo, hi, when = day, day, "today"
    elif re.search(r"\b(?:coming|next (?:few|seven|7)) days\b|\bupcoming\b|\bsoon\b|\bcalendar\b", q, re.I):
        lo, hi, when = day, day + _dt.timedelta(days=7), "in the next seven days"
    else:
        return None
    idx = next(((code, label) for rx, code, label in _CAL_INDEX if re.search(rx, q, re.I)), None)
    return {"from": lo.isoformat(), "to": hi.isoformat(), "when": when, "index": idx[0] if idx else "", "label": idx[1] if idx else ""}


def calendar_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """The companies still due in the window, by day, biggest first within a day as the calendar lists them, with the calendar's caveat. Pure:
    tested."""
    who = f"{ask['label']} companies" if ask.get("label") else "companies"
    if not isinstance(data, dict):
        return ["- FinLit could not read its results calendar right now, so no dates are given; nothing is guessed. Ask again in a few minutes."]
    rows = [r for r in data.get("rows") or [] if isinstance(r, dict) and ask["from"] <= str(r.get("date") or "") <= ask["to"]]
    span = ask["from"] if ask["from"] == ask["to"] else f"{ask['from']} to {ask['to']}"
    if not rows:
        return [f"- FinLit's results calendar holds no {who} due to report results {ask['when']} ({span}); nothing is guessed "
                "(finlitventures.com/results)."]
    q = data.get("quarter")
    ql = (q.get("label") if isinstance(q, dict) else None) or ""
    out = [f"- {who[0].upper()}{who[1:]} due to report{(' ' + ql) if ql else ''} results {ask['when']} ({span}), from FinLit's results calendar "
           "(board meetings for results as announced to the exchanges; a date can move until the company files) (finlitventures.com/results):"]
    days: Dict[str, List[str]] = {}
    for r in rows[:CAL_SHOWN]:
        days.setdefault(str(r["date"]), []).append(f"{r.get('name') or r.get('symbol')} ({r.get('symbol')})")
    for d, names in sorted(days.items()):
        dd = _dt.date.fromisoformat(d)
        out.append(f"- {dd:%a} {dd.day} {dd:%b}: " + ", ".join(names) + ".")
    if len(rows) > CAL_SHOWN:
        out.append(f"- And {len(rows) - CAL_SHOWN} more on the calendar page.")
    return out


async def calendar_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The results calendar for the window, then calendar_lines; a failed read is said, never guessed."""
    params = {"status": "due", "sort": "date", "dir": "asc", "limit": 100, "from": ask["from"], "to": ask["to"]}
    if ask.get("index"):
        params["index"] = ask["index"]
    try:
        data = await gw.json("/api/results/quarter", params, subject="The results calendar")
    except Exception:
        data = None
    return calendar_lines(ask, data if isinstance(data, dict) else None)


# OWN-AI single (the coordinator's queue, 23 Dec 2026): "How much GST did the government collect last month?" (FIS-11), "How does the power demand
# trend in India look this year?" (M6-26) and "What do high-frequency indicators (GST, e-way bills, power, fuel) say about demand?" (ECO-17) were
# "not held" with no model, though FinLit keeps the official monthly releases (/api/alt-data: the GST Network's GST revenue, CEA's generation and
# peak demand, FADA's vehicle registrations, AMFI's fund flows), each month with its link and its change on the month and the year. Given as
# published; a figure the question names that FinLit does not keep (e-way bills, fuel sales) is said as not held; which companies gain is not
# worked out from these figures.
MONTHLY_TOPICS: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (     # (pattern, what, series keys)
    (r"\bgst\b[^?]{0,40}\b(?:collect\w*|revenue|mop-?up|receipts?)\b|\b(?:collect\w*|revenue|how much)\b[^?]{0,40}\bgst\b", "GST collections",
     ("gst_gross", "gst_net")),
    (r"\b(?:power|electricity) (?:demand|generation|consumption|output)\b|\bpeak (?:power |electricity )?demand\b", "power demand",
     ("cea_gen_total", "cea_gen_total_growth", "cea_gen_ytd_growth", "cea_peak_demand")),
    (r"\bvehicle (?:sales|registrations?)\b|\bauto (?:retail )?sales\b|\bvahan\b|\bfada\b", "vehicle registrations", ("veh_total", "veh_2w", "veh_pv")),
    (r"\bmutual fund (?:net )?(?:inflows?|flows?)\b|\b(?:inflows?|flows?) (?:into|to) (?:equity )?(?:mutual )?funds\b|\bamfi\b", "fund flows",
     ("mf_net_flow", "mf_equity_net_flow")),
)
_MONTHLY_MIX = re.compile(r"\bhigh[- ]frequency (?:indicators|data)\b", re.I)
_MONTHLY_MIX_KEYS = ("gst_gross", "cea_gen_total", "veh_total")
_MONTHLY_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bwould\b|\bforecast\b|\bpredict\w*\b|\bexpect\w*\b|\bcouncil\b|\brates?\b|\bslabs?\b|"
                          r"\bhow does\b[^?]{0,20}\bwork|\bwhat is (?:a |the )?gst\b|\bsip\b", re.I)
_MONTHLY_ABSENT = ((r"\be-?way bills?\b", "e-way bills"), (r"\bfuel\b|\bdiesel\b|\bpetrol\b", "fuel sales"), (r"\bupi\b", "UPI"))


def monthly_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"keys", "absent", "gains"} for India's official monthly figures a question asks (GST collections, power demand, vehicle registrations,
    fund flows, or the high-frequency mix), with the ones it names that FinLit does not keep; None for advice, a forecast, GST rates or the
    council, SIP figures (not in these releases) or a meaning. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not q or _MONTHLY_NOT.search(q):
        return None
    keys: List[str] = list(_MONTHLY_MIX_KEYS) if _MONTHLY_MIX.search(q) else []
    for rx, _what, ks in MONTHLY_TOPICS:
        if re.search(rx, q, re.I):
            keys += [k for k in ks if k not in keys]
    if not keys:
        return None
    absent = [name for rx, name in _MONTHLY_ABSENT if re.search(rx, q, re.I)]
    gains = bool(re.search(r"\bwhich (?:listed )?(?:\w+ )?(?:companies|stocks)\b[^?]{0,30}\b(?:benefit|gain)\w*", q, re.I))
    return {"keys": keys, "absent": absent, "gains": gains}


def _month_of(m: str) -> str:
    try:
        d = _dt.date.fromisoformat(f"{m[:7]}-01")
        return f"{d:%b %Y}"
    except ValueError:
        return m


def _monthly_value(v: float, unit: str) -> str:
    if unit == "%":
        return f"{v:+.2f}%"
    if unit == "Rs crore":
        return f"Rs {v:,.0f} crore"
    return f"{v:,.2f} {unit}" if unit == "BU" else f"{v:,.0f} {unit}"


def monthly_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """Each series asked, its latest month as published with its changes on the month and the year and its official link; a series not yet
    read with its source's reason; the figures asked that FinLit does not keep. Pure: tested."""
    if not isinstance(data, dict) or not isinstance(data.get("series"), list):
        return ["- FinLit could not read its official monthly data right now, so no figure is given; nothing is guessed. Ask again in a few minutes."]
    by = {s.get("key"): s for s in data["series"] if isinstance(s, dict)}
    fams = data.get("families") if isinstance(data.get("families"), dict) else {}
    out = ["- From the official monthly releases FinLit keeps, as published (each with its release); they describe the economy, not where it goes next:"]
    for k in ask["keys"]:
        s = by.get(k) or {}
        last = s.get("latest") if isinstance(s.get("latest"), dict) else None
        label = s.get("label") or k
        if not last or not isinstance(last.get("value"), (int, float)):
            f = fams.get(s.get("family")) or {}
            why = f" ({str(f['why']).rstrip('.')})" if f.get("why") else ""
            out.append(f"- {label}: FinLit's official monthly data holds no figure yet{why}; nothing is guessed.")
            continue
        unit = str(s.get("unit") or "")
        ch = [f"{x:+.2f}% {name}" for x, name in ((s.get("mom"), "on the month"), (s.get("yoy"), "on a year")) if isinstance(x, (int, float))]
        src = (fams.get(s.get("family")) or {}).get("name")
        tail = "; ".join(x for x in (src, last.get("link")) if x)
        out.append(f"- {label}: {_monthly_value(float(last['value']), unit)} in {_month_of(str(last.get('month') or ''))}"
                   + (f" ({', '.join(ch)})" if ch and unit != "%" else "") + (f" ({tail})" if tail else "") + ".")
    if ask.get("absent"):
        names = ask["absent"]
        said = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
        out.append(f"- {said[:1].upper()}{said[1:]}: FinLit's official monthly data "
                   "holds no such series; nothing is guessed.")
    if ask.get("gains"):
        out.append("- Which companies gain: not worked out from these figures; FinLit describes the figures, it does not pick companies.")
    return out


async def monthly_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The official monthly data, then monthly_lines; a failed read is said, never guessed."""
    try:
        data = await gw.json("/api/alt-data", None, subject="The official monthly data")
    except Exception:
        data = None
    return monthly_lines(ask, data if isinstance(data, dict) else None)


# OWN-AI (train 25, 23 Dec 2026): Indian index levels and returns with no model. "Where did the Nifty 50 and Sensex close today?" (MKT-01),
# "What is India VIX now, and what does a high reading mean?" (MKT-21) and "How much has the Nifty returned this year, and over 3, 5 and 10
# years?" (MKT-02) were "not held", though FinLit's index prices (/api/indices: each index's level, day move and date, Dhan's live level in
# the session, else FinEdge's close; India VIX among them) and daily closes (/api/indices/<code>/history, as many years as asked) are public. Levels with
# their source and time; returns worked from the closes, price only (dividends are not in an index's level), and a span longer than the history
# held is said as not held. The distance from a high and the trend stay with the index cards (cards.index_high_ask, index_trend_ask).
INDEX_NAMES: Tuple[Tuple[str, str, str], ...] = (       # (pattern, code, name), the longer names first
    (r"\bindia vix\b|\bindia volatility index\b", "INDVIX", "India VIX"), (r"\bbank nifty\b|\bnifty bank\b", "NIFBAN", "Nifty Bank"),
    (r"\bnifty midcap 100\b|\bnifty mid-?cap\b", "NIFMID100", "Nifty Midcap 100"),
    (r"\bnifty smallcap 100\b|\bnifty small-?cap\b", "NIFSMA100", "Nifty Smallcap 100"), (r"\bnifty it\b", "NIFIT", "Nifty IT"),
    (r"\bsensex\b", "SNSXSENSEX", "BSE Sensex"), (r"\bnifty(?: ?50)?\b", "NIF50", "Nifty 50"),
)
_INDEX_LEVEL = re.compile(r"\bclos(?:e|ed|ing)\b|\blevels?\b|\bwhere (?:is|are|did|does)\b|\btrading at\b|\bnow\b|\btoday\b|\bcurrent(?:ly)?\b|"
                          r"\bright now\b|\bat the moment\b", re.I)
_INDEX_RETURN = re.compile(r"\breturn(?:s|ed)?\b|\bgain(?:s|ed)?\b|\bperform(?:ed|ance)\b|\bup or down\b", re.I)
_INDEX_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bwould\b|\bforecast\b|\bpredict\w*\b|\bexpect\w*\b|\btarget\b|\bsupport\b|"
                        r"\bresistance\b|\bwhy\b|\bhigh\b(?! reading)|\btrend\b|\bopen interest\b|\bexpiry\b|\boptions?\b|\bcalls?\b|\bputs?\b|\bagainst\b|"
                        r"\bgold\b|\bbonds?\b|\breal estate\b|\bfutures?\b|\bcompanies\b|\bstocks?\b|\bfunds?\b|\betfs?\b|\bversus\b|\bvs\.?\b|\bcompare\w*\b|"
                        r"\bp/?e\b|\bvaluation\b|\bsip\b|\bif\b", re.I)


def index_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"kind": "level", "codes", "meaning"} for where up to four Indian indices stand (India VIX too, and what a reading means), or
    {"kind": "returns", "code", "years", "ytd"} for one index's price return this year and over whole years; None for a high, a trend, a
    reason, a forecast, a company, a fund or a valuation. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not q or _INDEX_NOT.search(q):
        return None
    found: List[Tuple[int, str, str]] = []
    rest = q
    for rx, code, name in INDEX_NAMES:
        m = re.search(rx, rest, re.I)
        if m:
            found.append((m.start(), code, name))
            rest = rest[:m.start()] + " " * (m.end() - m.start()) + rest[m.end():]       # "Nifty Bank" is not also "Nifty"
    if not found:
        return None
    codes = [c for _, c, _ in sorted(found)]
    if _INDEX_RETURN.search(q):
        if len(codes) != 1 or codes[0] == "INDVIX":
            return None
        years = sorted({int(n) for n in re.findall(r"\b(\d{1,2})[- ]?(?:years?|yrs?)\b", q)} |
                       {int(n) for n in re.findall(r"\b(\d{1,2})\s*(?:,|and|or)\s*(?=\d{1,2}[ ,]|\d{1,2} ?(?:and|or))", q)} |
                       ({1} if re.search(r"\b(?:one|1)[- ]year\b|\blast year\b|\bpast year\b|\bover a year\b", q, re.I) else set()))
        ytd = bool(re.search(r"\bthis year\b|\bytd\b|\byear to date\b|\bso far this year\b", q, re.I))
        if not years and not ytd:
            return None
        return {"kind": "returns", "code": codes[0], "years": years, "ytd": ytd}
    if not _INDEX_LEVEL.search(q):
        return None
    return {"kind": "level", "codes": codes[:4], "meaning": bool("INDVIX" in codes and re.search(r"\bmean\w*\b|\bwhat is a\b|\bhigh reading\b", q, re.I))}


VIX_MEANS = ("- What a reading means: India VIX is NSE's volatility index, the swing in the Nifty 50 that its option prices imply over the next "
             "30 days, as a yearly percentage. A higher reading means options price in larger swings, either way; it describes expectations "
             "priced in, not a direction.")


def index_level_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]]) -> List[str]:
    """Each index asked: its level, day move and date, with where the figure comes from. Pure: tested."""
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return ["- FinLit could not read its index prices right now, so no level is given; nothing is guessed. Ask again in a few minutes."]
    by = {str(x.get("code")): x for x in data["items"] if isinstance(x, dict)}
    out = ["- From FinLit's index prices (finlitventures.com/indices); they describe the latest levels, not where they go next:"]
    for code in ask["codes"]:
        x = by.get(code)
        name = next((n for _, c, n in INDEX_NAMES if c == code), code)
        if not x or not isinstance(x.get("close"), (int, float)):
            out.append(f"- {name}: FinLit's index prices hold no current level; nothing is guessed.")
            continue
        mv = ", ".join(v for v in (f"{x['changePct']:+.2f}%" if isinstance(x.get("changePct"), (int, float)) else "",
                                   f"{x['points']:+,.2f} points" if isinstance(x.get("points"), (int, float)) else "") if v)
        d = str(x.get("date") or "")[:10]
        try:
            dd = _dt.date.fromisoformat(d)
            day = f"{dd.day} {dd:%b %Y}"
        except ValueError:
            day = d
        live = x.get("source") == "dhan" and x.get("time") and data.get("marketOpen")
        how = (f"live in the session, Dhan, at {x['time']} IST" if live else
               ("the day's close, Dhan" if x.get("source") == "dhan" else "close, FinEdge"))
        out.append(f"- {x.get('name') or name}: {x['close']:,.2f} on {day}" + (f" ({mv} on the day)" if mv else "") + f" ({how}).")
    if ask.get("meaning"):
        out.append(VIX_MEANS)
    return out


def index_return_lines(ask: Dict[str, Any], hist: Optional[Dict[str, Any]]) -> List[str]:
    """One index's price return this year and over each whole span asked, from its daily closes (each from the last close on or before the
    start); yearly rates for spans over a year; a span longer than the closes held said as not held. Pure: tested."""
    code = ask["code"]
    name = next((n for _, c, n in INDEX_NAMES if c == code), code)
    rows = sorted(((r["d"], float(r["c"])) for r in (hist or {}).get("rows") or [] if isinstance(r, dict) and r.get("d") and isinstance(r.get("c"), (int, float))))
    if len(rows) < 2:
        return [f"- FinLit's index history holds no daily closes for {name}; nothing is guessed (finlitventures.com/indices)."]
    last_d, last_c = rows[-1]
    end = _dt.date.fromisoformat(last_d)

    def on_or_before(day: _dt.date) -> Optional[Tuple[str, float]]:
        got = [r for r in rows if r[0] <= day.isoformat()]
        return got[-1] if got else None
    out = [f"- {name}'s price return to its close of {last_c:,.2f} on {end.day} {end:%b %Y}, worked from FinLit's daily index closes "
           "(finlitventures.com/indices); price only, as an index's level leaves out dividends; past returns, not a guide to what comes next:"]
    if ask.get("ytd"):
        base = on_or_before(_dt.date(end.year - 1, 12, 31))
        if base:
            out.append(f"- This year (from the {base[1]:,.2f} close of {base[0]}): {(last_c / base[1] - 1) * 100:+.2f}%.")
        else:
            out.append(f"- This year: FinLit's history holds no close for the end of {end.year - 1}; nothing is guessed.")
    first = _dt.date.fromisoformat(rows[0][0])
    for n in ask.get("years") or []:
        start = end.replace(year=end.year - n) if not (end.month == 2 and end.day == 29) else end.replace(year=end.year - n, day=28)
        base = on_or_before(start)
        if not base or (start - first).days < -7:
            out.append(f"- {n} year{'s' if n > 1 else ''}: FinLit's index history starts on {first.day} {first:%b %Y}, so it holds no close "
                       f"{n} years back; nothing is guessed.")
            continue
        tot = last_c / base[1] - 1
        rate = f", {((1 + tot) ** (1 / n) - 1) * 100:+.2f}% a year" if n > 1 else ""
        out.append(f"- {n} year{'s' if n > 1 else ''} (from the {base[1]:,.2f} close of {base[0]}): {tot * 100:+.2f}% in all{rate}.")
    return out


def history_years(ask: Dict[str, Any]) -> int:
    """The years of daily closes to ask for: the longest span asked and one more (a span starts on the last close on or before its first
    day), at least the route's five, at most what it serves (indices.MAX_YEARS). The coordinator, 27 Dec 2026 (MKT-02): asking for five
    said ten years was not held though the route reaches further; the reply and the series document now ask for the same reach, and a
    span is said as not held only when the closes do not reach it. Pure: tested."""
    from ..indices import MAX_YEARS
    return max(5, min(MAX_YEARS, max([int(n) for n in ask.get("years") or [0]]) + 1))


async def index_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The index prices or one index's history, then the lines; a failed read is said, never guessed."""
    try:
        if ask["kind"] == "level":
            return index_level_lines(ask, await gw.json("/api/indices", None, subject="FinLit's index prices"))
        return index_return_lines(ask, await gw.json(f"/api/indices/{ask['code']}/history", {"years": history_years(ask) if main_rules() else 5},
                                                     subject="FinLit's index history"))
    except Exception:
        return (index_level_lines(ask, None) if ask["kind"] == "level" else
                [f"- FinLit could not read its index history right now, so no return is given; nothing is guessed. Ask again in a few minutes."])


# WRITER (the coordinator, 27 Dec 2026, 16:33, point A): "What is the Nifty's P/E now, and how does it compare with its 10-year average?"
# (MKT-07) was "not held", though FinLit's own index feed keeps each index's daily P/E, P/B and dividend yield for five years
# (/api/indices/{code}/valuation) and Learn's equity-risk-premium page records the Nifty 50's latest reading from it. Line one is the reading
# with its date and source; a ten-year history is said as not held (the feed keeps five). Never a verdict on cheap or dear.
_VALUE_ASK = re.compile(r"\bp/?e\b|\bprice[- ]to[- ]earnings\b|\bp/?b\b|\bprice[- ]to[- ]book\b|\bdividend yield\b|\bvaluation\b", re.I)
_VALUE_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bforecast\b|\bpredict\w*\b|\btarget\b|\bwill\b|\bwhat is (?:a|the) p/?e ratio\b|"
                        r"\bexpensive\b|\bcheap\b|\bovervalued\b|\bundervalued\b|\bcompan(?:y|ies)\b|\bstocks?\b|\bfunds?\b", re.I)
_VALUE_SRC = re.compile(r"(Nifty 50) P/E (\d{1,3}\.\d{1,2}), P/B (\d{1,3}\.\d{1,2}), dividend yield (\d{1,2}\.\d{1,2})%, valuation date "
                        r"(\d{1,2} [A-Z][a-z]{2} \d{4})")


def value_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"code", "name", "long"} for one Indian index's P/E (or P/B, dividend yield) asked; "long": years asked beyond the five the feed keeps.
    None for a company, a fund, a verdict or the ratio's meaning. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _VALUE_ASK.search(q) or _VALUE_NOT.search(q):
        return None
    spans = [(m.start(), m.end(), c, n) for rx, c, n in INDEX_NAMES for m in [re.search(rx, q, re.I)] if m and c != "INDVIX"]
    # "Nifty Bank's P/B": the bare "Nifty" inside "Nifty Bank" is no second index (#2873 review, point 5)
    found = [(a, c, n) for a, b, c, n in spans if not any(a2 <= a and b <= b2 and (b2 - a2) > (b - a) for a2, b2, _, _ in spans)]
    if len(found) != 1:
        return None
    _, code, name = found[0]
    long = max([int(n) for n in re.findall(r"\b(\d{1,2})[- ]?(?:years?|yrs?)\b", q)] + [0])
    measure = "pb" if re.search(r"\bp/?b\b|\bprice[- ]to[- ]book\b", q, re.I) and not re.search(r"\bp/?e\b|\bprice[- ]to[- ]earnings\b", q, re.I) \
        else "dy" if re.search(r"\bdividend yield\b", q, re.I) and not re.search(r"\bp/?[eb]\b", q, re.I) else "pe"
    return {"code": code, "name": name, "long": long if long > 5 else 0, **({"measure": measure} if measure != "pe" else {})}


def value_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], learn: Optional[Tuple[str, str]] = None) -> List[str]:
    """The index's P/E now with its date, its five-year median and where today sits, from FinLit's index feed; else the feed's latest
    reading as Learn records it (`learn`: (the recorded text, the page link)); a ten-year history said as not held. Pure: tested."""
    out: List[str] = []
    key = ask.get("measure") or "pe"
    label, pct = {"pe": ("P/E", ""), "pb": ("P/B", ""), "dy": ("dividend yield", "%")}[key]
    st = ((data or {}).get("stats") or {}).get(key) if isinstance(data, dict) else None
    rows = (data or {}).get("rows") or [] if isinstance(data, dict) else []
    if st and isinstance(st.get("now"), (int, float)) and rows:
        d = str((rows[-1] or {}).get("d") or "")[:10]
        try:
            dd = _dt.date.fromisoformat(d)
            day = f"{dd.day} {dd:%b %Y}"
        except ValueError:
            dd, day = None, d
        whose = "today's" if dd == _dt.date.today() else "that day's"     # a named past day is never "today" (#2873 review, point 5)
        line = f"- The {ask['name']}'s {label} was {st['now']:.2f}{pct} on {day}, from FinLit's index feed (finlitventures.com/premium/markets)"
        if isinstance(st.get("median"), (int, float)) and isinstance(st.get("pctile"), (int, float)):
            line += (f"; over the five years FinLit holds, its median was {st['median']:.2f}{pct}, and the {label} was lower than {whose} on "
                     f"{st['pctile']:.0f}% of those days")
        out.append(line + ".")
    elif learn and ask["code"] == "NIF50":
        m = _VALUE_SRC.search(learn[0])
        if m:
            out.append(f"- The Nifty 50's P/E was {m.group(2)} on {m.group(5)}, with a P/B of {m.group(3)} and a dividend yield of {m.group(4)}%, "
                       f"from FinLit's index feed as FinLit Learn records it (FinLit Learn: The equity risk premium · "
                       f"finlitventures.com{learn[1]}).")
    if not out:
        return [f"- FinLit could not read the {ask['name']}'s valuation right now, so no {label} is given; nothing is guessed. Ask again in a few minutes."]
    if ask.get("long"):        # run 6 (MKT-07): line one itself says the reach held, in plain words, never a later part alone
        held = f"FinLit holds five years of this history, not {ask['long']}, so no {ask['long']}-year average is given"
        if "; over the five years FinLit holds, its median" in out[0]:
            out[0] = out[0].replace("; over the five years FinLit holds, its median", f"; {held}. Over those five years its median", 1)
        else:
            out[0] = f"{out[0]} {held[0].upper()}{held[1:]}."
    return out


def _value_learn() -> Optional[Tuple[str, str]]:
    """The Nifty 50's latest valuation as Learn's equity-risk-premium page records it from FinLit's index feed: (text, link), else None."""
    try:
        from pathlib import Path
        doc = json.loads((Path(__file__).resolve().parents[1] / "learn" / "data" / "concepts" / "B68.json").read_text(encoding="utf-8"))
        src = next((x for x in doc.get("sections") or [] if x.get("key") == "src"), None)
        text = re.sub(r"<[^>]{0,300}>", " ", str((src or {}).get("body_html") or ""))
        return (" ".join(text.split()), str(doc.get("path") or "/learn/economy/equity-risk-premium")) if text else None
    except Exception:  # noqa: BLE001
        return None


async def value_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The index route first (as the member: a plan without it, or a failed read, falls to Learn's record), then the lines."""
    try:
        data = await gw.json(f"/api/indices/{ask['code']}/valuation", {"years": 5}, subject="FinLit's index valuations")
    except Exception:
        data = None
    return value_lines(ask, data, _value_learn())


# WRITER (the coordinator, 28 Dec 2026, point 3, ruling 3): "Which industries had the largest foreign institutional selling and domestic
# institutional buying in the last quarter?" (M6-20) was "not held", though NSDL's fortnightly FPI report by sector (/api/flows/sectors, every
# plan) holds the foreign part. Line one is the held part: FPIs' net equity investment by sector over the period asked, summed from the
# fortnights inside it (how many of them were read is said); domestic institutions' flows are not published by sector, said as not held.
_SECFLOW_WHO = re.compile(r"\b(?:fpis?|fiis?|foreign (?:institutional|portfolio)(?: investors?)?|foreign investors?|overseas investors?)\b", re.I)
_SECFLOW_WHAT = re.compile(r"\b(?:sell\w*|sold|buy\w*|bought|flows?|outflows?|inflows?|invest\w*|pulled out|put in)\b", re.I)
_SECFLOW_BY = re.compile(r"\b(?:sectors?|industr(?:y|ies)|sector-?wise|by sector)\b", re.I)
_SECFLOW_NOT = re.compile(r"\bshould\b|\bbuy now\b|\bwill\b|\bwould\b|\bforecast\w*\b|\bpredict\w*\b|\bexpect\w*\b|\bwhy\b|\bif\b|"
                          r"\bwhat (?:is|are|does)\b|\bmean\b|\bturned\b|\bbreadth\b", re.I)
SECFLOW_SHOWN = 5


def sector_flow_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"span": "quarter" | "month" | "fortnight", "dii": domestic institutions asked too} for which sectors foreign investors sold or bought;
    None for a reason, a forecast, advice, a meaning or a sector's turn (sector_turns). Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not (_SECFLOW_WHO.search(q) and _SECFLOW_WHAT.search(q) and _SECFLOW_BY.search(q)) or _SECFLOW_NOT.search(q):
        return None
    span = "quarter" if re.search(r"\bquarter\b|\bq[1-4]\b|\bthree months\b", q, re.I) else ("month" if re.search(r"\bmonth\b", q, re.I) else "fortnight")
    return {"span": span, "dii": bool(re.search(r"\bdiis?\b|\bdomestic (?:institution\w*|funds?|investors?)\b|\bmutual funds?\b", q, re.I))}


def _span_of(span: str, today: Any) -> Tuple[Any, Any, str]:
    """(first day, last day, label) of the last whole calendar quarter or month before today; ("", "", "") for the newest fortnight. Pure."""
    from datetime import date as _date, timedelta as _td
    if span == "quarter":
        q0 = _date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
        end = q0 - _td(days=1)
        start = _date(end.year, end.month - 2, 1)
        return start, end, f"{start:%b}–{end:%b %Y}"
    if span == "month":
        end = today.replace(day=1) - _td(days=1)
        return end.replace(day=1), end, f"{end:%B %Y}"
    return "", "", ""


def sector_flow_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], today: Optional[Any] = None) -> List[str]:
    """FPIs' net equity investment by sector over the span asked, largest selling and largest buying, from NSDL's fortnights inside it; the
    domestic side said as not published by sector. Pure: tested."""
    from datetime import date as _date, datetime as _dtm, timedelta as _td, timezone as _tz
    d = today or _dtm.now(_tz(_td(hours=5, minutes=30))).date()
    src = "NSDL's fortnightly FPI report by sector, on FinLit's FII and DII page (finlitventures.com/fii-dii)"
    dii = ("- Domestic institutions' buying and selling is not published by sector (NSDL's report covers foreign portfolio investors only), so "
           "FinLit doesn't hold which industries domestic institutions bought; nothing is guessed.") if ask.get("dii") else ""
    if not isinstance(data, dict):
        return ["- FinLit couldn't read NSDL's FPI flows by sector just now, so no figure is given; nothing is guessed. Ask again in a few minutes."] + ([dii] if dii else [])
    fns = [f for f in data.get("fortnights") or [] if isinstance(f, dict) and len(str(f.get("start") or "")) == 10 and len(str(f.get("end") or "")) == 10]
    start, end, label = _span_of(ask["span"], d)
    if start:
        inside = [f for f in fns if str(start) <= f["start"] and f["end"] <= str(end)]
    else:
        inside = sorted((f for f in fns if f.get("status") == "ok"), key=lambda f: f["end"], reverse=True)[:1]
        label = inside[0].get("label") or f"{inside[0]['start']} to {inside[0]['end']}" if inside else ""
    ok = [f for f in inside if f.get("status") == "ok"]
    if not ok:
        return [f"- FinLit holds no FPI figures by sector for {label or 'the latest fortnight'}; nothing is guessed (finlitventures.com/fii-dii)."] + ([dii] if dii else [])
    net: Dict[str, float] = {}
    for f in ok:
        for x in f.get("sectors") or []:
            if isinstance(x, dict) and x.get("sector") and isinstance(x.get("equityNetCr"), (int, float)):
                net[str(x["sector"])] = net.get(str(x["sector"]), 0.0) + float(x["equityNetCr"])
    want = 6 if ask["span"] == "quarter" else 2                             # NSDL reports two fortnights a month
    part = (f" ({len(ok)} of its {want} fortnights held)" if len(ok) < want else f" ({want} fortnights)") if start else ""
    sold = sorted(((k, v) for k, v in net.items() if v < 0), key=lambda kv: kv[1])[:SECFLOW_SHOWN]
    bought = sorted(((k, v) for k, v in net.items() if v > 0), key=lambda kv: -kv[1])[:SECFLOW_SHOWN]
    cr = lambda v: f"₹{abs(v):,.0f} Cr"                                     # noqa: E731
    out = [f"- Foreign portfolio investors' net equity investment by sector, {label}{part}, from {src}: "
           + (f"the largest net selling was in {', '.join(f'{k} ({cr(v)})' for k, v in sold)}" if sold else "no sector was sold on net")
           + (f"; the largest net buying in {', '.join(f'{k} ({cr(v)})' for k, v in bought)}" if bought else "; no sector was bought on net") + "."]
    if dii:
        out.append(dii)
    return out


async def sector_flow_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """NSDL's FPI flows by sector (every plan), then the lines; a failed read is said, never guessed."""
    try:
        data = await gw.json("/api/flows/sectors", None, subject="NSDL's fortnightly FPI flows by sector")
    except Exception:
        data = None
    return sector_flow_lines(ask, data if isinstance(data, dict) else None)


# WRITER (the coordinator, 28 Dec 2026, point 3, ruling 2): "How did the market react the last five times the RBI cut rates?" (MKT-06) was
# "not held", though FinLit's RBI decisions (/api/macro: each repo-rate change with its date, public) and the Nifty 50's daily closes
# (/api/indices/NIF50/history, public) hold every part. Each cut's date and the Nifty 50's move over one fixed, named window (1 trading day
# and 1 month after the decision day), every row shown, no average offered as a rule; fewer cuts held than asked: said how many.
_CUTS_ASK = re.compile(r"\b(?:rbi|reserve bank|repo)\b.{0,60}?\bcut(?:s|ting)?\b|\b(?:rate|repo) cuts?\b", re.I)
_CUTS_MARKET = re.compile(r"\b(?:market|nifty|sensex|stocks?|shares?)\b", re.I)
_CUTS_REACT = re.compile(r"\breact\w*\b|\bdo(?:ne)?\b|\bdid\b|\bmove[ds]?\b|\bperform\w*\b|\bresponded?\b|\bafter\b", re.I)
_CUTS_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bwould\b|\bnext\b|\bexpect\w*\b|\bforecast\w*\b|\bpredict\w*\b|\bif\b|"
                       r"\bhike[ds]?\b|\bloans?\b|\bemi\b|\bdeposits?\b|\bbonds?\b|\bfed\b", re.I)
_WORD_NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}
CUTS_MAX = 10


def cuts_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"n"} for how the Indian market moved after the RBI's last n repo-rate cuts (5 when no number is asked, at most CUTS_MAX); None for a
    hike, a forecast, advice, loans or deposits. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not (_CUTS_ASK.search(q) and _CUTS_MARKET.search(q) and _CUTS_REACT.search(q)) or _CUTS_NOT.search(q):
        return None
    m = re.search(r"\blast (\d{1,2}|two|three|four|five|six|seven|eight|ten)\b", q, re.I)
    n = (int(m.group(1)) if m.group(1).isdigit() else _WORD_NUMBERS[m.group(1).lower()]) if m else 5
    return {"n": max(1, min(n, CUTS_MAX))}


def _close_on(rows: Sequence[Tuple[str, float]], day: str, after: bool = False) -> Optional[Tuple[str, float]]:
    """The close on or before `day` (or the first close after it, with `after`), else None. Pure."""
    if after:
        return next((r for r in rows if r[0] > day), None)
    got = [r for r in rows if r[0] <= day]
    return got[-1] if got else None


def cuts_lines(ask: Dict[str, Any], macro_data: Optional[Dict[str, Any]], hist: Optional[Dict[str, Any]]) -> List[str]:
    """Each of the RBI's last n repo-rate cuts with the Nifty 50's move 1 trading day and 1 month after the decision day, from the closes;
    a cut the closes do not reach is said, never guessed. Pure: tested."""
    from datetime import date as _date, timedelta as _td
    cuts = sorted((x for x in ((macro_data or {}).get("decisions") or []) if isinstance(x, dict) and isinstance(x.get("bp"), (int, float))
                   and x["bp"] < 0 and len(str(x.get("date") or "")) == 10), key=lambda x: str(x["date"]), reverse=True)
    if not cuts:
        return ["- FinLit's RBI decisions hold no repo-rate cut to measure against; nothing is guessed (finlitventures.com/macro)."]
    rows = sorted((str(r["d"]), float(r["c"])) for r in ((hist or {}).get("rows") or []) if isinstance(r, dict) and r.get("d")
                  and isinstance(r.get("c"), (int, float)))
    pick = cuts[:ask["n"]]
    fewer = f" FinLit's RBI decisions hold {len(pick)}, not {ask['n']}." if len(pick) < ask["n"] else ""
    span = "" if len(pick) < 2 else f" ({_dmy(str(pick[-1]['date']))} to {_dmy(str(pick[0]['date']))})"
    out = [f"- The Nifty 50 after the RBI's last {len(pick)} repo-rate cut{'s' if len(pick) != 1 else ''}{span}, from FinLit's RBI decisions "
           "(finlitventures.com/macro) and the Nifty 50's daily closes, each move from the close on the decision day to the close 1 trading "
           f"day and 1 month later{';' + fewer[:-1] if fewer else ''}:"]

    def fmt(day: str) -> str:
        y, mth, dd = (int(x) for x in day.split("-"))
        return f"{dd} {_date(y, mth, dd):%b %Y}"
    days_up, months_up, days_n, months_n = 0, 0, 0, 0
    for c in pick:
        day = str(c["date"])
        said = f"- {fmt(day)}: repo rate cut {abs(c['bp']):g} basis points" + (f" to {c['rate']:g}%" if isinstance(c.get("rate"), (int, float)) else "")
        base = _close_on(rows, day)
        if not base or base[0] < (_date.fromisoformat(day) - _td(days=5)).isoformat():
            out.append(f"{said}; FinLit's Nifty 50 closes do not reach that date, so no move is given.")
            continue
        nxt = _close_on(rows, day, after=True)
        month = _close_on(rows, (_date.fromisoformat(day) + _td(days=30)).isoformat())
        parts = []
        if nxt:
            parts.append(f"1 day {100 * (nxt[1] / base[1] - 1):+.2f}% (close of {fmt(nxt[0])})")
            days_n, days_up = days_n + 1, days_up + (nxt[1] > base[1])
        if month and month[0] > base[0] and month[0] >= (_date.fromisoformat(day) + _td(days=25)).isoformat():
            parts.append(f"1 month {100 * (month[1] / base[1] - 1):+.2f}% (close of {fmt(month[0])})")
            months_n, months_up = months_n + 1, months_up + (month[1] > base[1])
        out.append(f"{said}; Nifty 50 " + ("; ".join(parts) if parts else "no later close held yet") + f", from {base[1]:,.2f} on {fmt(base[0])}.")
    if days_n:                                  # MKT-06 (the coordinator, 28 Dec 2026, point 6): the finding leads, counts only, no average
        cuts_said = f"the RBI's last {len(pick)} repo-rate cut{'s' if len(pick) != 1 else ''}"
        them = "it" if days_n == 1 else "them"
        out.insert(1, f"- FinLit's Nifty 50 closes cover {days_n} of {cuts_said}: " if days_n < len(pick) else f"- After {cuts_said}, ")
        out[1] += (f"the index was higher a day later after {days_up} of {them}" if days_n < len(pick) else f"the Nifty 50 was higher a day later after {days_up} of {days_n}")
        out[1] += ((f", and higher a month later after {months_up}" + (f" of {months_n}" if months_n != days_n else "")) if months_n else "") + " (finlitventures.com/macro)."
    out.append("- Past moves do not say how the market will meet the next cut; no average is drawn from so few cases.")
    return out



def _dmy(day: str) -> str:
    from datetime import date as _date
    d = _date.fromisoformat(day)
    return f"{d.day} {d:%b %Y}"


async def cuts_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The RBI decisions, then the Nifty 50's closes back to the oldest cut asked; a failed read is said, never guessed."""
    from datetime import date as _date
    try:
        macro_data = await gw.json("/api/macro", None, subject="FinLit's RBI decisions")
    except Exception:
        return ["- FinLit could not read its RBI decisions right now, so no move is given; nothing is guessed. Ask again in a few minutes."]
    days = sorted((str(x.get("date")) for x in (macro_data or {}).get("decisions") or [] if isinstance(x, dict)
                   and isinstance(x.get("bp"), (int, float)) and x["bp"] < 0 and len(str(x.get("date") or "")) == 10), reverse=True)[:ask["n"]]
    years = min(30, max(5, _date.today().year - int(days[-1][:4]) + 1)) if days else 5
    try:
        hist = await gw.json("/api/indices/NIF50/history", {"years": years}, subject="FinLit's index history")
    except Exception:
        hist = None
    return cuts_lines(ask, macro_data if isinstance(macro_data, dict) else None, hist if isinstance(hist, dict) else None)


# OWN-AI (train 25, 23 Dec 2026): "Which data releases are due this week, and what is expected?" (ECO-20) and "What are the big market events
# this week (data, central banks, results, expiries)?" (NEW-12) were "not held" with no model, though the Global Desk's economic calendar
# (/api/world/calendar, behind the desk switch) lists each release with its IST time, country, importance for India, the forecast cell as its
# source publishes it, and the prior; and FinLit's results calendar holds the Nifty 50's results dates (calendar_read). Listed by time; an
# expected figure is the calendar's published consensus or nowcast with its source, never FinLit's view; F&O expiries are not in either
# calendar and are said as not held.
_EVENTS_ASK = re.compile(r"\bdata releases?\b|\beconomic (?:data|calendar|events?|releases?)\b|\bmarket events?\b|\b(?:big|key|major) events?\b|"
                         r"\bmacro (?:data|events?|calendar)\b|\bcentral bank meetings?\b", re.I)
_EVENTS_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bhow will\b|\bwould\b|\bif\b|\bimpact\w*\b|\baffect\w*\b|\bmean for\b|\bwhy\b|\blast week\b|"
                         r"\bhistor\w*\b|\breacted\b", re.I)
EVENTS_SHOWN = 15


def events_ask(question: str, today: Optional[Any] = None) -> Optional[Dict[str, Any]]:
    """{"from", "to", "when", "results", "expiry", "expected"} for the week's (or a day's) scheduled releases and events; None for an impact,
    a reason, a past week, history or advice. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _EVENTS_ASK.search(q) or _EVENTS_NOT.search(q):
        return None
    day = today or _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).date()
    if re.search(r"\bnext week\b", q, re.I):
        lo = day + _dt.timedelta(days=7 - day.weekday())
        hi, when = lo + _dt.timedelta(days=6), "next week"
    elif re.search(r"\btomorrow\b", q, re.I):
        lo = hi = day + _dt.timedelta(days=1)
        when = "tomorrow"
    elif re.search(r"\btoday\b", q, re.I):
        lo, hi, when = day, day, "today"
    elif re.search(r"\bthis week\b|\bcoming days\b|\bupcoming\b|\bdue\b", q, re.I):
        lo, hi, when = day, day + _dt.timedelta(days=6 - day.weekday()), "this week"
    else:
        return None
    return {"from": lo.isoformat(), "to": hi.isoformat(), "when": when, "results": bool(re.search(r"\bresults?\b|\bearnings\b", q, re.I)),
            "expiry": bool(re.search(r"\bexpir\w*\b", q, re.I)), "expected": bool(re.search(r"\bexpected\b|\bconsensus\b|\bforecasts?\b", q, re.I))}


def events_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], why: str = "") -> List[str]:
    """The window's releases of high importance for India, by IST time, with country, the published forecast cell (when asked) and the prior.
    Pure: tested."""
    from .world import CLOSED
    span = ask["from"] if ask["from"] == ask["to"] else f"{ask['from']} to {ask['to']}"
    if why.startswith(CLOSED):
        return [desk_closed_line(f"the economic releases and meetings due {ask['when']}", f"- {why} (finlitventures.com/world/calendar)")]
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        return ["- FinLit could not read its economic calendar right now, so no events are given; nothing is guessed. Ask again in a few minutes."]
    evs = sorted((e for e in data["events"] if isinstance(e, dict) and ask["from"] <= str(e.get("day") or "") <= ask["to"] and e.get("importance") == 3),
                 key=lambda e: str(e.get("at") or ""))
    if not evs:
        return [f"- FinLit's economic calendar holds no release of high importance for India {ask['when']} ({span}); nothing is guessed "
                "(finlitventures.com/world/calendar)."]
    out = [f"- Releases and meetings of high importance for India {ask['when']} ({span}), from the Global Desk's economic calendar, times in IST "
           "(finlitventures.com/world/calendar)" + ("; an expected figure is the calendar's published consensus or nowcast with its source, not "
                                                    "FinLit's view" if ask.get("expected") else "") + ":"]
    for e in evs[:EVENTS_SHOWN]:
        try:
            dd = _dt.date.fromisoformat(str(e["day"]))
            when = f"{dd:%a} {dd.day} {dd:%b}" + (f", {e['time']}" if e.get("time") else "")
        except (ValueError, KeyError):
            when = str(e.get("ist") or e.get("day"))
        bits = []
        fc = e.get("forecast") if isinstance(e.get("forecast"), dict) else None
        if ask.get("expected") and fc and fc.get("value") not in (None, ""):
            bits.append(f"{fc.get('label') or 'Forecast'} ({fc.get('source') or 'source not named'}) {fc['value']}")
        if e.get("prior") not in (None, ""):
            bits.append(f"prior {e['prior']}")
        if e.get("actual") not in (None, ""):
            bits.append(f"actual {e['actual']}")
        out.append(f"- {when}: {e.get('countryName') or e.get('country')}, {e.get('title')}" + (f"; {'; '.join(bits)}" if bits else "") + ".")
    if len(evs) > EVENTS_SHOWN:
        out.append(f"- And {len(evs) - EVENTS_SHOWN} more of high importance on the calendar page.")
    return out


async def events_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The economic calendar for the window (the desk closed is said in its words), then, when results are asked, the Nifty 50's results due in
    the same window, and the F&O expiries said as not held."""
    try:
        data = await gw.json("/api/world/calendar", {"from": ask["from"], "to": ask["to"]}, subject="The Global Desk's economic calendar")
        out = events_lines(ask, data if isinstance(data, dict) else None)
    except Exception as e:
        out = events_lines(ask, None, str(e))
    if ask.get("results"):
        out += await calendar_read(gw, {"from": ask["from"], "to": ask["to"], "when": ask["when"], "index": "NIFTY50", "label": "Nifty 50"})
    if ask.get("expiry"):
        out.append("- F&O expiries: FinLit's calendars do not hold the exchanges' expiry dates; nothing is guessed." if not branch_rules() else
                   "- F&O expiries: FinLit's calendars do not hold the exchanges' expiry dates; nothing is guessed. The rule is on FinLit Learn's "  # the coordinator,
                   "page \"Options arithmetic and SEBI's F&O rules\" (finlitventures.com/learn/economy/options-payoffs-greeks-and-sebi-fo-rules): "  # 28 Dec 2026: the
                   "all of an exchange's equity derivatives expire on one day, Tuesday or Thursday, under SEBI's circular of 26 May 2025.")    # page, with the rule
    return out


# OWN-AI (train 25, 23 Dec 2026): "Which sectors led and lagged this week?" (MKT-14) was "not held" with no model, though FinLit's index board
# (/api/indices/board, Gold and Platinum: every index's return over 1 week, 1 month and 3 months from its daily closes) and index prices
# (/api/indices: each index's name, group and day move) hold the NSE sector indices' moves. The sectors that rose most and least over the
# span asked, by their NSE sector index; Sector Pulse's states (which sectors turned) stay with turns_ask.
_SECTOR_MOVE = re.compile(r"\b(?:which|what) (?:nse |indian )?sectors?\b.{0,40}?\b(?:led|lagg?(?:ed|ing)|gain(?:ed|ing)?|rose|fell|outperform\w*|"
                          r"underperform\w*|best|worst|top|bottom|up|down|did (?:well|best|worst|badly))\b|\bsectors?\b.{0,30}\b(?:leaders?|laggards?|"
                          r"gainers?|losers?)\b|\bsector (?:performance|returns?|moves?)\b", re.I)
_SECTOR_MOVE_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bnext\b|\bwhy\b|\bturn(?:ed|s|ing)?\b|\bshift\w*\b|\bstrength\b|\bstocks?\b|"
                              r"\bcompan(?:y|ies)\b|\bfunds?\b|\bfii\b|\bdii\b|\bflows?\b|\bif\b", re.I)
SECTOR_SPANS = {"today": ("d1", "today"), "week": ("w1", "over the last week (5 sessions)"), "month": ("m1", "over the last month (21 sessions)"),
                "quarter": ("m3", "over the last 3 months (63 sessions)")}
SECTORS_SHOWN = 3


def sector_move_ask(question: str) -> Optional[str]:
    """"today", "week", "month" or "quarter" when the question asks which sectors led or lagged over that span; None for Sector Pulse's states,
    a reason, a forecast, stocks, funds or flows. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not _SECTOR_MOVE.search(q) or _SECTOR_MOVE_NOT.search(q):
        return None
    if re.search(r"\btoday\b|\bthis session\b", q, re.I):
        return "today"
    if re.search(r"\b(?:this|past|last) (?:week|5 sessions)\b|\bweekly\b", q, re.I):
        return "week"
    if re.search(r"\b(?:this|past|last) month\b", q, re.I):
        return "month"
    if re.search(r"\b(?:this|past|last) (?:quarter|3 months|three months)\b", q, re.I):
        return "quarter"
    return None


def sector_move_lines(span: str, feed: Optional[Dict[str, Any]], board: Optional[Dict[str, Any]] = None) -> List[str]:
    """The NSE sector indices that rose most and least over the span (the day from the index prices, longer spans from the index board).
    Pure: tested."""
    key, words = SECTOR_SPANS[span]
    if not isinstance(feed, dict) or not isinstance(feed.get("items"), list):
        return ["- FinLit could not read its index prices right now, so no sector moves are given; nothing is guessed. Ask again in a few minutes."]
    secs = {str(x["code"]): x for x in feed["items"] if isinstance(x, dict) and x.get("group") == "Sector" and x.get("exchange") == "NSE"
            and x.get("code")}
    moves: List[Tuple[float, str]] = []
    if key == "d1":
        moves = [(float(x["changePct"]), str(x.get("name"))) for x in secs.values() if isinstance(x.get("changePct"), (int, float))]
        as_of = max((str(x.get("date") or "")[:10] for x in secs.values()), default="")
    else:
        if isinstance(board, dict) and board.get("ready") is False:
            return ["- FinLit's index board holds no returns yet: it is being prepared (each index's returns over a week, a month and 3 "
                    "months); nothing is guessed. Ask again in a few minutes."]
        rows = [r for r in (board or {}).get("items") or [] if isinstance(r, dict) and str(r.get("code")) in secs]
        moves = [(float(r["ret"][key]), str(secs[str(r["code"])].get("name"))) for r in rows
                 if isinstance(r.get("ret"), dict) and isinstance(r["ret"].get(key), (int, float))]
        as_of = max((str(r.get("asOf") or "") for r in rows), default="")
    if len(moves) < 2 * SECTORS_SHOWN:
        return [f"- FinLit's index data holds no sector index moves {words}; nothing is guessed (finlitventures.com/indices)."]
    moves.sort(reverse=True)
    fmt = lambda ms: "; ".join(f"{n} {v:+.2f}%" for v, n in ms)    # noqa: E731
    up = sum(1 for v, _ in moves if v > 0)
    return [f"- The NSE sector indices {words}" + (f", to {as_of}" if as_of else "") + ", from FinLit's index data (finlitventures.com/indices); "
            "price moves of each sector's index, which describe the past, not what comes next:",
            f"- Led: {fmt(moves[:SECTORS_SHOWN])}.", f"- Lagged: {fmt(moves[-SECTORS_SHOWN:][::-1])}.",
            f"- {up} of the {len(moves)} sector indices rose{', ' + str(len(moves) - up) + ' fell or were flat' if up < len(moves) else ''}."]


async def sector_move_read(gw: Any, span: str) -> List[str]:
    """The index prices (names, groups, the day's move) and, for longer spans, the index board's returns."""
    try:
        feed = await gw.json("/api/indices", None, subject="FinLit's index prices")
    except Exception:
        return sector_move_lines(span, None)
    if SECTOR_SPANS[span][0] == "d1":
        return sector_move_lines(span, feed)
    try:
        board = await gw.json("/api/indices/board", None, subject="FinLit's index board")
    except Exception:
        return ["- FinLit could not read its index board right now, so no sector returns are given; nothing is guessed. Ask again in a few minutes."]
    return sector_move_lines(span, feed, board)


# OWN-AI (train 25, 23 Dec 2026): "When is the next RBI MPC, FOMC and ECB meeting?" (CBK-03) and "What did the Fed decide at its last meeting,
# and how did members vote?" (CBK-02) were "not held" with no model, though the Global Desk's economic calendar (/api/world/calendar, behind
# the desk switch) carries a policy tile: for the RBI, the Fed, the ECB and the Bank of Japan, the next meeting's date and time in IST and the
# last decision's figure with the one before it. Dates and figures as the calendar holds them; a vote split, the statement's wording, the
# projections and any forecast of the next decision are not in the tile and are said as not held. The repo rate on its own stays with the
# India economy card.
POLICY_BANKS: Tuple[Tuple[str, str, str], ...] = (
    (r"\brbi\b|\breserve bank\b|\bmpc\b|\bmonetary policy committee\b", "in-rbi-policy", "RBI Monetary Policy Committee"),
    (r"\bfed\b|\bfomc\b|\bfederal reserve\b", "us-fomc", "US Federal Reserve (FOMC)"),
    (r"\becb\b|\beuropean central bank\b", "ea-ecb", "European Central Bank"),
    (r"\bboj\b|\bbank of japan\b", "jp-boj", "Bank of Japan"),
)
_POLICY_NEXT = re.compile(r"\bnext (?:\w+ )?(?:\w+ )?meetings?\b|\bwhen is the next\b|\bupcoming (?:policy )?meetings?\b|\bmeeting dates?\b", re.I)
_POLICY_LAST = re.compile(r"\blast (?:\w+ )?meeting\b|\bdecide[ds]?\b|\blatest (?:policy )?decision\b|\blast decision\b|\blatest meeting\b", re.I)
_POLICY_NOT = re.compile(r"\bshould\b|\bbuy\b|\bsell\b|\bwill\b|\bwould\b|\bif\b|\bexpect\w*\b|\bprice[ds]?\b|\bodds\b|\bforecast\w*\b|\bpredict\w*\b|"
                         r"\bdot plot\b|\bminutes\b|\bwording\b|\bproject(?:ed|ion|ions)?\b|\bhow does\b|\baffect\w*\b|\bimpact\w*\b|\bwhy\b", re.I)


def policy_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"codes", "next", "last", "votes"} for the next meeting dates or the last decision of the RBI, the Fed, the ECB or the Bank of Japan;
    None for a forecast, priced odds, the dot plot, minutes, wording, projections, effects or a reason. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not q or _POLICY_NOT.search(q):
        return None
    codes = [c for rx, c, _ in POLICY_BANKS if re.search(rx, q, re.I)]
    nxt, last = bool(_POLICY_NEXT.search(q)), bool(_POLICY_LAST.search(q))
    if not codes or not (nxt or last):
        return None
    return {"codes": codes, "next": nxt, "last": last, "votes": bool(re.search(r"\bvot(?:e|ed|es|ing)\b|\bdissent\w*\b", q, re.I))}


def policy_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], why: str = "") -> List[str]:
    """Each central bank asked: its next meeting (IST) and, when asked, its last decision against the one before, from the calendar's policy
    tile. Pure: tested."""
    from .world import CLOSED
    if why.startswith(CLOSED):
        return [desk_closed_line("the central banks' meeting dates and decisions", f"- {why} (finlitventures.com/world/calendar)")]
    items = (((data or {}).get("tiles") or {}).get("policy") or {}).get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return ["- FinLit could not read its economic calendar right now, so no meeting dates are given; nothing is guessed. Ask again in a few minutes."]
    by = {str(x.get("code")): x for x in items if isinstance(x, dict)}
    out = ["- From the Global Desk's economic calendar, policy meetings (finlitventures.com/world/calendar), times in IST; they describe the "
           "schedule and past decisions, not what comes next:"]
    for code in ask["codes"]:
        name = next(n for _, c, n in POLICY_BANKS if c == code)
        x = by.get(code)
        if not x:
            out.append(f"- {name}: FinLit's economic calendar holds no meeting for it; nothing is guessed.")
            continue
        bits = []
        if ask.get("next") or not ask.get("last"):
            n = x.get("next") or {}
            bits.append(f"next meeting {n['ist']}" + (f" ({n['note']})" if n.get("note") else "") if n.get("ist") else
                        f"next meeting not held ({str(x.get('nextWhy') or 'no future date read yet').rstrip('.')})")
        if ask.get("last"):
            la = x.get("last") or {}
            if la.get("value") not in (None, ""):
                bits.append(f"last decision {la.get('ist')}: rate {la['value']}" + (f", against {la['prior']} before" if la.get("prior") not in (None, "") else "")
                            + (f" ({la['source']})" if la.get("source") else ""))
            else:
                bits.append(f"last decision not held ({str(x.get('lastWhy') or 'no decision figure read yet').rstrip('.')})")
        out.append(f"- {name}: " + "; ".join(bits) + (f" [source: {x['source']}]" if x.get("source") else "") + ".")
    if ask.get("votes"):
        out.append("- How members voted: FinLit's calendar holds the decision's figure, not the vote split; nothing is guessed. The central bank's own "
                   "statement gives it.")
    return out


async def policy_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The calendar (one day: the policy tile does not depend on the span), then policy_lines; the desk closed is said in its words."""
    day = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).date().isoformat()
    try:
        data = await gw.json("/api/world/calendar", {"from": day, "to": day}, subject="The Global Desk's economic calendar")
        return policy_lines(ask, data if isinstance(data, dict) else None)
    except Exception as e:
        return policy_lines(ask, None, str(e))


# OWN-AI (train 25, 23 Dec 2026): one named economic release from the Global Desk's economic calendar (/api/world/calendar, behind the desk
# switch). "What did the latest US jobs report show (payrolls, unemployment, wages)?" (ECO-12), "What were India's manufacturing and services
# PMIs this month?" (ECO-16), "When is the next US CPI release, and at what time in India?" (NEW-15) and "How are US crude inventories and rig
# counts trending?" (CMD-06) were "not held" with no model, though the calendar holds each release's IST time, actual, published forecast and
# prior. The latest reading against its forecast and prior, the next date, or the recent readings for a trend; what the calendar does not
# carry (rig counts) is said as not held; causes and forecasts of the figures are not given.
RELEASES: Tuple[Tuple[str, Tuple[str, ...], str], ...] = (
    (r"\b(?:us |u\.s\. |american )?jobs report\b|\bnon-?farm payrolls?\b|\bus payrolls?\b", ("us-payrolls", "us-unemployment", "us-earnings"),
     "US jobs report"),
    (r"\b(?:us|u\.s\.|american) (?:cpi|consumer price index|consumer prices)\b", ("us-cpi",), "US CPI"),
    (r"\bindia'?s? (?:hsbc )?(?:manufacturing|services|composite|flash)?(?: and (?:manufacturing|services))?\s*pmis?\b|"
     r"\bindian? (?:manufacturing|services) pmis?\b", ("in-pmi-mfg", "in-pmi-svc"), "India PMIs (HSBC)"),
    (r"\b(?:us )?crude (?:oil )?(?:inventories|stocks|stockpiles)\b", ("us-crude-stocks",), "US crude oil inventories (EIA)"),
)
_RELEASE_NOT = re.compile(r"\bwhy\b|\bwhat drove\b|\bdrivers?\b|\bdifference between\b|\bwhat is (?:us |the )?(?:core )?pce\b|\bshould\b|\bbuy\b|"
                          r"\bsell\b|\bwill\b|\bwould\b|\bif\b|\bexpect\w*\b|\baffect\w*\b|\bimpact\w*\b|\brevis\w*\b|\bhow (?:is|are) .{0,20} calculated\b", re.I)
RELEASE_TREND_N = 6


def release_ask(question: str) -> Optional[Dict[str, Any]]:
    """{"codes", "label", "mode": "last" | "next" | "trend", "rigs"} for one named release's latest reading, next date or recent readings;
    None for a cause, a concept, a revision, a forecast or advice. Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not q or _RELEASE_NOT.search(q):
        return None
    hit = next(((codes, label) for rx, codes, label in RELEASES if re.search(rx, q, re.I)), None)
    if not hit:
        return None
    if re.search(r"\bnext\b|\bwhen is\b|\bwhen does\b|\bupcoming\b|\bdue\b", q, re.I):
        mode = "next"
    elif re.search(r"\btrend\w*\b|\bover the (?:last|past)\b|\brecent (?:weeks|months)\b|\blast (?:few|\d+) (?:weeks|months|readings)\b", q, re.I):
        mode = "trend"
    elif re.search(r"\blatest\b|\blast\b|\bthis month\b|\bshow(?:ed)?\b|\bwhat (?:was|were|is|are)\b|\bnow\b", q, re.I):
        mode = "last"
    else:
        return None
    return {"codes": list(hit[0]), "label": hit[1], "mode": mode, "rigs": bool(re.search(r"\brigs?\b|\brig counts?\b", q, re.I))}


def release_span(mode: str, today: _dt.date) -> Tuple[str, str]:
    """The calendar days to read: ahead for the next date, behind for a reading or a trend (the route serves at most 62 days)."""
    return ((today.isoformat(), (today + _dt.timedelta(days=62)).isoformat()) if mode == "next" else
            ((today - _dt.timedelta(days=62)).isoformat(), today.isoformat()))


def release_lines(ask: Dict[str, Any], data: Optional[Dict[str, Any]], why: str = "", now_iso: str = "") -> List[str]:
    """The release's latest reading (actual, published forecast with its source, prior), its next date, or its recent readings, from the
    calendar rows. Pure: tested."""
    from .world import CLOSED
    if why.startswith(CLOSED):
        return [desk_closed_line(f"the release dates and readings of {ask['label']}", f"- {why} (finlitventures.com/world/calendar)")]
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        return ["- FinLit could not read its economic calendar right now, so no release is given; nothing is guessed. Ask again in a few minutes."]
    now = now_iso or _dt.datetime.now(_dt.timezone.utc).isoformat()
    rows = sorted((e for e in data["events"] if isinstance(e, dict) and e.get("code") in ask["codes"] and e.get("at")), key=lambda e: str(e["at"]))
    out = [f"- {ask['label']}, from the Global Desk's economic calendar (finlitventures.com/world/calendar), times in IST; figures as released, "
           "forecasts as their sources publish them, not FinLit's view:"]
    for code in ask["codes"]:
        mine = [e for e in rows if e["code"] == code]
        if ask["mode"] == "next":
            ahead = [e for e in mine if str(e["at"]) >= now]
            if not ahead:
                out.append(f"- FinLit's economic calendar holds no coming {code_title(mine, code)} in the next 62 days; nothing is guessed.")
                continue
            e = ahead[0]
            fc = e.get("forecast") if isinstance(e.get("forecast"), dict) else None
            out.append(f"- Next {e.get('title')} ({e.get('countryName')}): {e.get('ist')}" + (f"; {fc.get('label')} ({fc.get('source')}) {fc['value']}"
                       if fc and fc.get("value") not in (None, "") else "") + (f"; prior {e['prior']}" if e.get("prior") not in (None, "") else "") + ".")
            continue
        done = [e for e in mine if str(e["at"]) < now and e.get("actual") not in (None, "")]
        if not done:
            out.append(f"- FinLit's economic calendar holds no released {code_title(mine, code)} in the last 62 days; nothing is guessed.")
            continue
        if ask["mode"] == "trend":
            pts = done[-RELEASE_TREND_N:]
            out.append(f"- {pts[-1].get('title')}, the last {len(pts)} releases: " + "; ".join(f"{e.get('ist', '').split(',')[0]} {e['actual']}" for e in pts) + ".")
            continue
        e = done[-1]
        fc = e.get("forecast") if isinstance(e.get("forecast"), dict) else None
        bits = [f"actual {e['actual']}"] + ([f"{fc.get('label')} ({fc.get('source')}) {fc['value']}"] if fc and fc.get("value") not in (None, "") else []) + \
            ([f"prior {e['prior']}"] if e.get("prior") not in (None, "") else [])
        out.append(f"- {e.get('title')} ({e.get('ist')}): " + "; ".join(bits) + ".")
    if ask.get("rigs"):
        out.append("- Rig counts: FinLit's calendar does not hold the weekly rig count; nothing is guessed.")
    return out


def code_title(rows: List[Dict[str, Any]], code: str) -> str:
    return str(rows[-1].get("title")) if rows else {"us-payrolls": "US nonfarm payrolls", "us-unemployment": "US unemployment rate",
                                                     "us-earnings": "US average hourly earnings", "us-cpi": "US CPI",
                                                     "in-pmi-mfg": "India manufacturing PMI", "in-pmi-svc": "India services PMI",
                                                     "us-crude-stocks": "US crude oil inventories"}.get(code, code)


async def release_read(gw: Any, ask: Dict[str, Any]) -> List[str]:
    """The calendar over the span the mode needs, then release_lines; the desk closed is said in its words."""
    a, b = release_span(ask["mode"], _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).date())
    try:
        data = await gw.json("/api/world/calendar", {"from": a, "to": b}, subject="The Global Desk's economic calendar")
        return release_lines(ask, data if isinstance(data, dict) else None)
    except Exception as e:
        return release_lines(ask, None, str(e))


async def _data_of(gw: Any, name: str, args: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    from . import tools as T
    got = await T.run(gw, name, args)
    if got.get("error"):
        return None
    try:
        return json.loads(got["text"]).get("data") or {}
    except (ValueError, TypeError):
        return None


async def _quick_reads(gw: Any, question: str, named: Sequence[str], until: float) -> List[Tuple[str, Dict[str, Any], Any]]:
    """Reads made now, without a model, when nothing usable was read yet: the companies named (their cards) and FinLit Learn's pieces on the
    question's words (keywords and FinLit's own vectors; no outside API). Within the time left; a read not done in time is left out."""
    from . import tools as T
    jobs: List[Tuple[str, Dict[str, Any], Awaitable[Any]]] = []
    for s in list(dict.fromkeys(x.upper() for x in named if x))[:CARD_READS]:
        jobs.append(("get_company_card", {"symbol": s}, T.run(gw, "get_company_card", {"symbol": s})))

    doc = None if named else industry_doc(question)
    search_args: Dict[str, Any] = {"query": question[:200]}
    grow = growth_ask(question) if named and hasattr(gw, "json") else None
    risky = risk_ask(question) if hasattr(gw, "json") else None

    async def risk_job() -> Dict[str, Any]:
        lines = await risk_read(gw, risky, named)              # type: ignore[arg-type]
        if not lines:
            return {"error": True}
        return {"text": json.dumps({"tool": "get_risk", "data": {"lines": lines}}), "error": False}
    if risky:
        jobs.insert(0, ("get_risk", {"kind": risky["kind"]}, risk_job()))
    newsy = news_ask(question) if hasattr(gw, "json") else None

    async def news_job() -> Dict[str, Any]:
        got = await T.run(gw, "get_world_stories", {"hours": newsy["hours"], "words": newsy["words"][:80], "limit": STORIES_SHOWN})  # type: ignore[index]
        if got.get("error"):                                # a desk not read is never "no story": said as not read, or closed as the desk says
            from .world import CLOSED
            why = str(got.get("text") or "")
            line = (desk_closed_line("the latest world news stories", f"- {why} (finlitventures.com/world)") if why.startswith(CLOSED) else
                    "- FinLit could not read its Global Desk right now, so no story is given; nothing is guessed. Ask again in a few minutes.")
            return {"text": json.dumps({"tool": "get_desk_stories", "data": {"lines": [line]}}), "error": False}
        try:
            data = json.loads(got["text"]).get("data") or {}
        except (ValueError, TypeError):
            return {"error": True}
        return {"text": json.dumps({"tool": "get_desk_stories", "data": {"lines": news_lines(newsy, data)}}), "error": False}  # type: ignore[arg-type]
    if newsy:
        jobs.insert(0, ("get_desk_stories", {"words": newsy["words"]}, news_job()))
    dealy = deals_ask(question) if hasattr(gw, "json") else None

    async def deals_job() -> Dict[str, Any]:
        ask: Dict[str, Any] = dealy                          # type: ignore[assignment]
        deals, filings = await asyncio.gather(
            _data_of(gw, "get_bulk_block_deals", {"days": min(365, ask["days"]), "kind": ask["deals"], "limit": DEALS_SHOWN}) if ask["deals"]
            else asyncio.sleep(0, None),
            _data_of(gw, "get_news_and_filings", {"kind": "news", "query": "QIP", "limit": 30}) if ask["qip"] else asyncio.sleep(0, None))
        lines = deals_lines(ask, deals, filings)
        if not lines:
            return {"error": True}
        return {"text": json.dumps({"tool": "get_deals_qips", "data": {"lines": lines}}), "error": False}
    if dealy:
        jobs.insert(0, ("get_deals_qips", {"period": dealy["period"]}, deals_job()))
    worldy = world_ask(question) if hasattr(gw, "json") and not named else None

    async def world_job() -> Dict[str, Any]:
        lines = await world_read(gw, worldy)                  # type: ignore[arg-type]
        return {"text": json.dumps({"tool": "get_world_driver" if worldy["kind"] == "driver" else "get_world_brief",   # type: ignore[index]
                                    "data": {"lines": lines}}), "error": False}
    if worldy:
        name_ = "get_world_driver" if worldy["kind"] == "driver" else "get_world_brief"
        jobs.insert(0, (name_, {"code": worldy["code"]} if worldy["kind"] == "driver" else {"edition": worldy["edition"]}, world_job()))
    markety = market_ask(question) if hasattr(gw, "json") and not named and not worldy else None

    async def market_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_world_markets", "data": {"lines": await market_read(gw, markety)}}),   # type: ignore[arg-type]
                "error": False}
    if markety:
        jobs.insert(0, ("get_world_markets", {"keys": markety["keys"]}, market_job()))
    release = release_ask(question) if hasattr(gw, "json") and not named else None

    async def release_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_release", "data": {"lines": await release_read(gw, release)}}),   # type: ignore[arg-type]
                "error": False}
    if release:
        jobs.insert(0, ("get_release", {"codes": release["codes"], "mode": release["mode"]}, release_job()))
    policy = policy_ask(question) if hasattr(gw, "json") and not named else None

    async def policy_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_policy_meetings", "data": {"lines": await policy_read(gw, policy)}}),   # type: ignore[arg-type]
                "error": False}
    if policy:
        jobs.insert(0, ("get_policy_meetings", {"codes": policy["codes"]}, policy_job()))
    secty = sector_move_ask(question) if hasattr(gw, "json") and not named else None

    async def sector_move_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_sector_moves", "data": {"lines": await sector_move_read(gw, secty)}}),   # type: ignore[arg-type]
                "error": False}
    if secty:
        jobs.insert(0, ("get_sector_moves", {"span": secty}, sector_move_job()))
    eventy = events_ask(question) if hasattr(gw, "json") and not named else None

    async def events_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_week_events", "data": {"lines": await events_read(gw, eventy)}}),   # type: ignore[arg-type]
                "error": False}
    if eventy:
        jobs.insert(0, ("get_week_events", {"from": eventy["from"], "to": eventy["to"]}, events_job()))
    indexy = index_ask(question) if hasattr(gw, "json") and not named else None

    async def index_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_index_levels", "data": {"lines": await index_read(gw, indexy)}}),   # type: ignore[arg-type]
                "error": False}
    if indexy:
        jobs.insert(0, ("get_index_levels", {"kind": indexy["kind"]}, index_job()))
    valuey = value_ask(question) if main_rules() and hasattr(gw, "json") and not named and not indexy else None

    async def value_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_index_valuation", "data": {"lines": await value_read(gw, valuey)}}),   # type: ignore[arg-type]
                "error": False}
    if valuey:
        jobs.insert(0, ("get_index_valuation", {"code": valuey["code"]}, value_job()))
    secflowy = sector_flow_ask(question) if branch_rules() and hasattr(gw, "json") and not named else None

    async def secflow_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_sector_fpi_flows", "data": {"lines": await sector_flow_read(gw, secflowy)}}),   # type: ignore[arg-type]
                "error": False}
    if secflowy:
        jobs.insert(0, ("get_sector_fpi_flows", {"span": secflowy["span"]}, secflow_job()))
    cutsy = cuts_ask(question) if branch_rules() and hasattr(gw, "json") and not named else None

    async def cuts_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_rate_cut_moves", "data": {"lines": await cuts_read(gw, cutsy)}}),   # type: ignore[arg-type]
                "error": False}
    if cutsy:
        jobs.insert(0, ("get_rate_cut_moves", {"n": cutsy["n"]}, cuts_job()))
    monthy = monthly_ask(question) if hasattr(gw, "json") and not named else None

    async def month_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_official_monthly_data", "data": {"lines": await monthly_read(gw, monthy)}}),   # type: ignore[arg-type]
                "error": False}
    if monthy:
        jobs.insert(0, ("get_official_monthly_data", {"keys": monthy["keys"]}, month_job()))
    caly = calendar_ask(question) if hasattr(gw, "json") and not named and not eventy else None   # the week's events carry it themselves

    async def cal_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_results_calendar", "data": {"lines": await calendar_read(gw, caly)}}),   # type: ignore[arg-type]
                "error": False}
    if caly:
        jobs.insert(0, ("get_results_calendar", {"from": caly["from"], "to": caly["to"]}, cal_job()))
    holdy = holders_ask(question, named) if hasattr(gw, "json") else None

    async def hold_job() -> Dict[str, Any]:
        return {"text": json.dumps({"tool": "get_shareholding", "data": {"lines": await holders_read(gw, holdy)}}),   # type: ignore[arg-type]
                "error": False}
    if holdy:
        jobs.insert(0, ("get_shareholding", {"symbol": holdy["symbol"]}, hold_job()))
    docy = doc_ask(question, named) if hasattr(gw, "json") else None

    async def doc_job() -> Dict[str, Any]:
        lines = await doc_read(gw, docy, question)            # type: ignore[arg-type]
        return {"text": json.dumps({"tool": "search_company_filings", "data": {"lines": lines}}), "error": False}
    if docy:
        jobs.insert(0, ("search_company_filings", {"symbol": docy["symbol"]}, doc_job()))
    etfy = etf_ask(question) if hasattr(gw, "json") and not named else None

    async def etf_job() -> Dict[str, Any]:
        lines = await etf_read(gw, etfy)                     # type: ignore[arg-type]
        return {"text": json.dumps({"tool": "list_etfs", "data": {"lines": lines}}), "error": False}
    if etfy:
        jobs.insert(0, ("list_etfs", {"category": etfy["category"]}, etf_job()))
    ipoy = (ipo_ask(question) or ipo_kind_ask(question)) if hasattr(gw, "json") else None

    async def ipo_job() -> Dict[str, Any]:
        try:
            data = await gw.json("/api/ipos/history", subject="The IPO record")
        except Exception:
            data = None
        lines = ipo_lines(ipoy, data if isinstance(data, dict) else None)           # type: ignore[arg-type]
        return {"text": json.dumps({"tool": "get_ipo_calendar", "data": {"lines": lines}}), "error": False}
    if ipoy:
        jobs.insert(0, ("get_ipo_calendar", {"kind": ipoy["kind"]}, ipo_job()))
    fundy = fund_ask(question) if hasattr(gw, "json") and not named else None

    async def funds_job() -> Dict[str, Any]:
        ask: Dict[str, Any] = fundy                          # type: ignore[assignment]
        params: Dict[str, Any] = {"plan": "Direct", "extra": "true", "size": FUNDS_SHOWN if not ask.get("name") else 10}
        if ask.get("name"):
            params["q"] = ask["name"]
        else:
            params.update({"subs": ask["sub"], "sort": ask["sort"], "dir": ask["dir"]})
        try:
            data = await gw.json("/api/mf", params, subject="Mutual funds")
        except Exception:
            data = None
        lines = fund_lines(ask, data if isinstance(data, dict) else None)
        return {"text": json.dumps({"tool": "search_funds", "data": {"lines": lines}}), "error": False}
    if fundy:
        jobs.insert(0, ("search_funds", {k: v for k, v in fundy.items() if k in ("sub", "sort", "name")}, funds_job()))
    mine = my_ask(question) if hasattr(gw, "json") and not named else None

    async def my_job() -> Dict[str, Any]:
        tool = "get_my_portfolio" if mine == "portfolio" else "get_my_watchlists"
        me, got = await asyncio.gather(gw.json("/api/auth/me", subject="Your account"), T.run(gw, tool, {}), return_exceptions=True)
        plan = str((me or {}).get("plan") or "") if isinstance(me, dict) else ""
        admin = isinstance(me, dict) and str(((me or {}).get("user") or {}).get("role") or "") == "admin"
        data, err = None, ""
        if isinstance(got, dict) and not got.get("error"):
            try:
                data = json.loads(got["text"]).get("data") or {}
            except (ValueError, TypeError):
                data = None
        else:
            err = str(got.get("text") if isinstance(got, dict) else got)
        lines = my_lines(mine, data, err, plan, admin)   # type: ignore[arg-type]
        return {"text": json.dumps({"tool": tool, "data": {"lines": lines}}), "error": False}
    if mine:
        jobs.insert(0, ("get_my_portfolio" if mine == "portfolio" else "get_my_watchlists", {}, my_job()))
    flowy = flow_ask(question) if hasattr(gw, "json") and not named else None

    async def flow_job() -> Dict[str, Any]:
        try:                                                 # read as the member: the Lab's own grant check decides, never this code
            data, err = await gw.json("/api/lab/flow", subject="The Order Flow"), ""
        except Exception as e:                               # ToolError: no grant (403 open by invitation), or the read failed
            data, err = None, str(e)
        lines = flow_lines(flowy, data if isinstance(data, dict) else None, err)   # type: ignore[arg-type]
        return {"text": json.dumps({"tool": "get_order_flow", "data": {"lines": lines}}), "error": False}
    if flowy:
        jobs.insert(0, ("get_order_flow", {"kinds": flowy["kinds"]}, flow_job()))

    async def growth_read() -> Dict[str, Any]:
        metric, first, last = grow                         # type: ignore[misc]
        syms = list(dict.fromkeys(x.upper() for x in named if x))[:GROWTH_READS]
        got = await asyncio.gather(*(_financials(gw, x) for x in syms), return_exceptions=True)
        lines = [ln for x, d in zip(syms, got) if isinstance(d, dict) and d for ln in growth_lines(x, d, metric, first, last, question)]
        if not lines:
            return {"error": True}
        return {"text": json.dumps({"tool": "get_growth", "data": {"lines": lines}}), "error": False}
    if grow:
        jobs.insert(0, ("get_growth", {"metric": grow[0], "from": f"FY{grow[1]:02d}", "to": f"FY{grow[2]:02d}"}, growth_read()))

    async def registry() -> Dict[str, Any]:
        got = await kpi_reads(gw, question, named, doc)
        if not got:
            return {"error": True}                       # nothing asked or held: left out, and the measure's honest line comes from unheld()
        return {"text": json.dumps({"tool": "get_kpis", "data": got}), "error": False}
    if kpi_measures(question) and hasattr(gw, "json"):
        jobs.insert(0, ("get_kpis", {"query": question[:200]}, registry()))
    screen = ownership_ask(question) if hasattr(gw, "json") else None

    async def owners() -> Dict[str, Any]:
        try:
            d = await gw.json("/api/ownership/screen", {**(screen or {}), "limit": OWNER_SHOWN}, subject="The shareholding screen")
        except Exception:
            return {"error": True}                       # an index not loaded, no filings yet: left out, and the reply says what FinLit has
        if not isinstance(d, dict) or "matches" not in d:
            return {"error": True}
        return {"text": json.dumps({"tool": "screen_shareholding", "data": {"lines": ownership_lines(d)}}), "error": False}
    if screen:
        jobs.insert(0, ("screen_shareholding", dict(screen), owners()))
    turn = turns_ask(question) if hasattr(gw, "json") and not named else None

    async def turns() -> Dict[str, Any]:
        from . import sector_turns
        args = {k: v for k, v in (turn or {}).items() if k in ("show", "month", "start")}
        try:
            got = turns_lines(await sector_turns.get_sector_history(gw, args), bool((turn or {}).get("confirmed")))
        except Exception:
            return {"error": True}                       # the history not loaded or not on the plan: left out, and the reply says what FinLit has
        if not got:
            return {"error": True}
        return {"text": json.dumps({"tool": "get_sector_history", "data": {"lines": got}}), "error": False}
    if turn is not None:
        jobs.insert(0, ("get_sector_history", dict(turn), turns()))

    async def pieces() -> Dict[str, Any]:
        got = opened = None
        cap = PIECES
        if doc:      # task #866: a question naming one industry reads that industry's own doc first (the open search ranked other docs first)
            # AI-CONTENT (23 Dec 2026, h2h M6-14): a Learn answer written for this very question (a concept doc's FAQ whose heading is the
            # member's question, word for word) comes before the industry doc: "Which Indian pharma companies received USFDA warning letters
            # ...?" names pharma, and the Pharmaceuticals doc's pieces, none on warning letters, hid the USFDA doc's answer. Both reads run
            # together (OWN-AI's review: a slow second read must not lose the doc's pieces at `until`), and the choice is made before the
            # marker: industry_doc is set only when the doc's own pieces are kept, so open-search pieces always go through the on-topic guard
            doc_read, open_read = await asyncio.gather(
                gw.json("/api/learn/pieces", {"q": question[:200], "id": doc, "limit": PIECES}),
                gw.json("/api/learn/pieces", {"q": question[:200], "symbols": "", "limit": PIECES}), return_exceptions=True)
            opened = open_read if isinstance(open_read, dict) else None
            found = [p for p in (opened or {}).get("pieces") or [] if isinstance(p, dict)]
            asked = [p for p in found if not written_for(p, question) and faq_reached(question, p.get("heading"), p.get("link"))] \
                if main_rules() else []
            if any(written_for(p, question) for p in found):
                got = opened
            elif asked:
                # OWN-AI (the coordinator, 27 Dec 2026): a FAQ asked by a clause of the question, or nearly, leads; the industry doc's own
                # pieces follow it, never dropped ("What tariff does the US charge on Indian textiles now?": the 10% on Indian goods since
                # July 2026, then the textiles doc's "the 50% ended from 7 Feb 2026", so a member who remembers 50% reads both). Not marked
                # as the industry's doc: every piece stays under the on-topic guard.
                # The asked FAQ's own page-mates from the open read stay beside it ("Is my bank deposit insured, and up to how much?": the
                # DICGC's ₹5 lakh, then what the cover leaves out, from the same page); the industry doc's pieces have room after them.
                theirs = [p for p in (doc_read.get("pieces") or [] if isinstance(doc_read, dict) else []) if isinstance(p, dict)]
                pages = {p.get("doc") for p in asked}
                mates = [p for p in found if p not in asked and p.get("doc") in pages]
                seen, joined = set(), []
                for p in asked + mates + theirs:
                    if (p.get("heading"), p.get("text")) not in seen:
                        seen.add((p.get("heading"), p.get("text")))
                        joined.append(p)
                got, cap = {"pieces": joined}, PIECES + len(asked)
            else:
                got = doc_read if isinstance(doc_read, dict) else None
                if (got or {}).get("pieces"):
                    search_args["industry_doc"] = doc       # read for the industry the question names (no_model: not for the on-topic guard)
                else:
                    got = opened    # the doc had nothing: the open read already made is the open search (a doc is set only with no company named)
        if not (got or {}).get("pieces") and not (doc and opened is not None):
            got = await gw.json("/api/learn/pieces", {"q": question[:200], "symbols": ",".join(named[:CARD_READS]), "limit": PIECES})
        return {"text": json.dumps({"tool": "search_documents", "data": {"learn": list((got or {}).get("pieces") or [])[:cap]}}), "error": False}
    topics = section_topics(question) if not named else []
    docs = sub_docs(question, doc) if topics or (not named and _SECTION_WORDS.search(question or "")) else []
    econ = dict(economy_docs(question)) if not named else {}
    docs = list(econ) + [d for d in docs if d not in econ][:max(0, SECTION_DOCS - len(econ))]

    async def sections() -> Dict[str, Any]:
        # the docs' sections as this member's plan shows them; the question is never sent (it would be kept in the docs' question log), the
        # sections are picked here by its topic (an economy doc the question names: by that doc's own keys, first)
        got = await asyncio.gather(*(gw.json("/api/learn/ai", {"id": d, "q": ""}) for d in docs), return_exceptions=True)
        leads = []
        for d, g in zip(docs, got):
            if d in econ and isinstance(g, dict):
                leads += section_pieces([g], econ[d], question)
        leads += section_pieces([g for d, g in zip(docs, got) if isinstance(g, dict) and d not in econ], topics, question)
        leads = leads[:SECTION_LINES]
        if not leads:
            return {"error": True}                       # nothing to add: the read is left out, as a read that failed is
        return {"text": json.dumps({"tool": "search_documents", "data": {"learn": [], "sections": leads}}), "error": False}
    # a question about the member's own access or lists (the Order Flow behind the Lab's invitation, their portfolio or watchlists) is answered
    # by that read alone: the open
    # search's nearest pieces (the Equity portfolio's plan table, an ETF tool) are not about it, and beside a "not open to this account" line
    # they made the honest reply read as a data answer (and counted it)
    if len(question.strip()) >= 2 and hasattr(gw, "json") and not flowy and not mine:
        if docs:         # first: facts_of shows the sections' leads before (and, when they answer, in place of) the open search's pieces
            jobs.append(("search_documents", {"query": question[:200], "industry_doc": docs[0], "sections": len(docs)}, sections()))
        jobs.append(("search_documents", search_args, pieces()))
    if not jobs:
        return []
    tasks = [asyncio.ensure_future(j) for _, _, j in jobs]
    done, pending = await asyncio.wait(tasks, timeout=max(0.5, until - time.monotonic()))
    for p in pending:
        p.cancel()
    out: List[Tuple[str, Dict[str, Any], Any]] = []
    for (name, args, _), t in zip(jobs, tasks):
        if t in done and not t.cancelled() and t.exception() is None:
            r = t.result()
            if isinstance(r, dict) and not r.get("error"):
                out.append((name, args, r.get("text")))
    return out


def written_for(piece: Any, question: str) -> bool:
    """A Learn piece written as the answer to this question: a FAQ whose heading is the question, word for word (case and spacing aside). Pure: tested."""
    def norm(x: Any) -> str:
        return " ".join(str(x or "").lower().split()).rstrip("?").strip()
    return isinstance(piece, dict) and bool(norm(question)) and norm(piece.get("heading")) == norm(question)


# OWN-AI (the coordinator, 27 Dec 2026, from WRITER's 252 not-held list: "an FAQ whose own question is the one asked must always win"): a
# member's question often joins two asks ("Why is copper called a barometer of the economy, and what is it signalling?"), and a Learn FAQ
# answers one of them ("Why is copper called a barometer of the economy?"). The question and the heading are each read whole and by their
# clauses (cut at ", and", ";", "?", ":" or " and what/why/how ..."); a clause of either that is the other's, or nearly (learn.search.is_asked:
# alike by FAQ_LEAD with three search words shared at least), makes the FAQ one asked. A clause of fewer than two search words never stands
# alone ("and why does it matter"), so a FAQ is never taken for one on a shared tail.
_ASK_WORDS = frozenset({"what", "why", "how", "which", "who", "when", "where", "is", "are", "does", "do", "did", "can", "could", "will",
                        "would", "has", "have"})


def asked_parts(text: str) -> List[str]:
    """A question whole, then each of its clauses of two search words or more (learn.search.words_of): cut after a word ending in ";", "?" or
    ":", at "and", "or" or "but" after a comma, and at "and" before a question word. Split on words, never by a backtracking pattern (CodeQL).
    Pure: tested."""
    from ..learn.search import words_of
    words = str(text or "").split()
    whole = " ".join(words).rstrip(" ?.")
    if not whole:
        return []
    clauses: List[List[str]] = [[]]
    for i, w in enumerate(words):
        nxt = words[i + 1].lower() if i + 1 < len(words) else ""
        low = w.lower()
        if low in ("and", "or", "but") and clauses[-1] and clauses[-1][-1].endswith(","):
            clauses.append([])
            continue
        if low == "and" and nxt in _ASK_WORDS and clauses[-1]:
            clauses.append([])
            continue
        clauses[-1].append(w)
        if w.endswith((";", "?", ":")):
            clauses.append([])
    out = [whole]
    for c in clauses:
        part = " ".join(c).strip(" ?.,;:")
        if part and part not in out and len(words_of(part)) >= 2:
            out.append(part)
    return out


def _heading_names(head: str) -> set:
    """The names and acronyms a FAQ heading carries ("IT", "Taiwan's" as "taiwan"), lower case: capitalised words that do not open the heading
    or a clause of it, and words in capitals, without India (FinLit's own country, never a subject that tells two FAQs apart)."""
    out, opens = set(), True
    for w in head.split():
        bare = w.strip("\"'()[],;:?!.")
        if bare.endswith(("'s", "’s")):
            bare = bare[:-2]
        if bare and (len(bare) >= 2 and bare.isupper() or (not opens and bare[:1].isupper())):
            out.add(bare.lower())
        opens = w.endswith(("?", ".", ";", ":"))
    return out - _COMMON


def faq_reached(question: str, heading: Any, link: Any = None) -> bool:
    """A Learn FAQ (its heading a question) written for this question or for one of its clauses: a clause of the heading is a clause of the
    question, case and spacing aside, or nearly (learn.search.is_asked). Never one on another subject: a name or acronym in the heading that the
    question does not carry ("Which IT companies grew fastest?" for "Which fertilizer companies grew fastest?", alike by three of five words),
    nor, when the question names an industry (industry_doc), another industry's report (its `link` outside that industry's pages); the question
    word for word is always asked. Pure: tested."""
    from ..learn.search import is_asked
    head = " ".join(str(heading or "").split())
    if not head.endswith("?") or not str(question or "").strip():
        return False
    low_q = str(question).lower()
    if " ".join(low_q.split()).rstrip(" ?") == head.lower().rstrip(" ?"):
        return True                     # the question word for word (written_for): always asked, whatever the doc
    if any(not re.search(r"\b" + re.escape(n) + r"\b", low_q) for n in _heading_names(head)):
        return False
    if isinstance(link, str) and link.startswith("/learn/sectors/"):
        ind = industry_doc(question)
        if ind and not re.split(r"[?#]", link, maxsplit=1)[0].rstrip("/").startswith(ind.rstrip("/")):
            return False
    mine, theirs = asked_parts(question), asked_parts(head)
    low = {x.lower() for x in theirs}
    return any(a.lower() in low or any(is_asked(a, b) for b in theirs) for a in mine)


def engine_of(rung: str) -> str:
    """The engine named on a no-model answer: our own writer's kept answer, or FinLit's data. Pure: tested."""
    return "finlit-own" if rung == "own" else "finlit-data"


_FACE_RX = dict(SUBJECTS)["face value"]


async def face_value_of(gw: Any, who: Sequence[str], until: float) -> Optional[Dict[str, Any]]:
    """The face value FinLit read for the one company named, from its newest current results-filing row (filing_statement_rows, superseded_at
    IS NULL), with the stock splits its corporate actions record after that filing; None when not exactly one company is named, no row holds
    it, or it cannot be read in time. Read only when the question names face value; never raises."""
    syms = list(dict.fromkeys(str(x).upper() for x in who if x))
    if len(syms) != 1:
        return None
    try:
        store = getattr(getattr(getattr(gw, "app", None), "state", None), "store", None)
        if store is None:
            return None

        async def read() -> Optional[Dict[str, Any]]:
            async with store.pool.acquire() as conn:
                r = await conn.fetchrow(
                    "SELECT row->'faceValue' AS fv, source_link, filed, page, period_end FROM filing_statement_rows "
                    "WHERE symbol = $1 AND superseded_at IS NULL AND jsonb_typeof(row->'faceValue') = 'number' "
                    "ORDER BY period_end DESC, filed DESC NULLS LAST LIMIT 1", syms[0])
            if r is None:
                return None
            fv = float(json.loads(r["fv"]) if isinstance(r["fv"], str) else r["fv"])
            if fv <= 0:
                return None
            since = r["filed"] or r["period_end"]
            splits: List[Dict[str, Any]] = []
            try:
                ev = await gw.json(f"/api/stocks/{syms[0]}/events", {})
                acts = ((ev or {}).get("data") or ev or {}).get("actions") or []
                splits = sorted([a for a in acts if isinstance(a, dict) and a.get("type") == "split" and str(a.get("date") or "") > since.isoformat()],
                                key=lambda a: str(a.get("date")))
            except Exception:  # noqa: BLE001  (no corporate actions read: the filing's figure with its date, which says when it holds)
                splits = []
            return {"symbol": syms[0], "value": fv, "link": r["source_link"], "filed": (r["filed"] or r["period_end"]).isoformat(),
                    "page": r["page"], "periodEnd": r["period_end"].isoformat(), "splits": splits}
        return await asyncio.wait_for(read(), timeout=max(0.5, min(3.0, until - time.monotonic())))
    except Exception:  # noqa: BLE001
        log.warning("ask ladder: the face value could not be read", exc_info=True)
        return None


async def _own_answer(gw: Any, question: str, until: float) -> Optional[Dict[str, Any]]:
    """Task #814 part 2 (NO-API.md F6): our own writer's kept answer to exactly this question (ask/ownwriter.answer_for), only once its gate is
    open (14 straight days scored at least equal to outside mode). Written from FinLit's data as the Free plan sees it, so the same for every
    member; checked for advice again before it is served. None otherwise; never raises, never waits past the rung's time."""
    try:
        store = getattr(getattr(getattr(gw, "app", None), "state", None), "store", None)
        if store is None:
            return None
        from . import ownwriter
        return await asyncio.wait_for(ownwriter.answer_for(store.pool, question), timeout=max(0.5, min(3.0, until - time.monotonic())))
    except Exception:
        log.warning("ask ladder: our own writer's answer could not be read", exc_info=True)
        return None


_RULES: "contextvars.ContextVar[Optional[bool]]" = contextvars.ContextVar("ask_branch_rules", default=None)


def main_rules() -> bool:
    """The coordinator's ruling (28 Dec 2026, #2873): the rules already on main run with the explained answers on, ask_explain_company's
    included. The switch is read once per answer, where the answer starts (_rungs); outside an answer, the switch itself."""
    v = _RULES.get()
    if v is None:
        from . import explain
        return explain.on()
    return bool(v)


def branch_rules() -> bool:
    """The rules #2900 and #2923 add: the explained answers on, for a general question only, so a company question is answered as #2921
    answers it, word for word, whichever switch is on (the coordinator, 29-30 Dec 2026: one gate, one place)."""
    from . import explainswitch
    return main_rules() and not explainswitch.company_question()


ON_TOPIC_ENV = "ASK_ONTOPIC"      # "off" stops the serve-time on-topic guard (default on)
ON_TOPIC_KEY = "ask:ontopic:{day}"


def _guard_on() -> bool:
    """The on-topic guard's switch alone (ON_TOPIC_ENV), never its test."""
    return (os.environ.get(ON_TOPIC_ENV) or "on").strip().lower() != "off"


def _on_topic_min() -> float:
    from .ontopic import ON_TOPIC
    return ON_TOPIC


_LEARN_CITE = re.compile(r"\(FinLit Learn: ([^›·()]+?) ›[^()]*?,\s*finlitventures\.com(/learn/[^\s()]+)\)")


def learn_pages(lines: Sequence[str]) -> List[Dict[str, str]]:
    """The Learn pages a no-model answer's lines cite, in order, once each: {"to", "label"}. Pure: tested."""
    out: List[Dict[str, str]] = []
    for line in lines:
        for doc, to in _LEARN_CITE.findall(line or ""):
            if not any(x["to"] == to for x in out):
                out.append({"to": to, "label": f"FinLit Learn: {doc.strip()}"})
    return out


def topic_score(question: str, text: str, named: str = "") -> Optional[float]:
    """OWN-AI, the coordinator's decision of 22 Dec 2026 ("an off-topic excerpt is worse than an honest 'not held'"): how far the best line of a
    no-model data answer is on the question's subject and topic, by B7's strict test (ask/ontopic.on_topic, the one the head-to-head grades
    with). None when the guard is off or the test fails, so the answer is served as before. Only the data rung's list of figures and Learn
    lines goes through it, and only when it holds Learn lines alone: answer cards, our own writer, Learn FAQ answers and a named company's
    figures are built for their question. Pure apart from the switch: tested."""
    if (os.environ.get(ON_TOPIC_ENV) or "on").strip().lower() == "off":
        return None
    try:
        from . import ontopic
        return float(ontopic.on_topic(question, text, named))
    except Exception:
        log.warning("ask ladder: the on-topic test failed; the answer is served as it is", exc_info=True)
        return None


async def count_topic(redis: Any, res: Dict[str, Any], tz: Any = None, checking: bool = False) -> None:
    """Today's guard counts (`ask:ontopic:<day>`: tested, hidden), so a week of member questions gives the hide rate. No question text."""
    if checking or redis is None or not ("onTopic" in res or "offTopic" in res):
        return
    try:
        key = ON_TOPIC_KEY.format(day=_today(tz))
        await redis.hincrby(key, "tested", 1)
        if "offTopic" in res:
            await redis.hincrby(key, "hidden", 1)
        await redis.expire(key, KEEP_DAYS * 86400)
    except Exception:
        log.warning("ask ladder: the on-topic count could not be kept", exc_info=True)


# A question about one company's own figures that names none and comes from no company page ("What is the bank's credit cost trend, and what is
# management guiding?", BNK-10) is not answered by the industry's lines (B7's dry run, 23 Dec 2026: a generic bank setting was served): it gets
# the honest reply, which asks for one company.
_ONE_UNNAMED = re.compile(r"\b(?:the|this) (?:bank|company|stock|firm|lender|insurer|business)'s\b|\bwhat is management guiding\b", re.I)


# A line saying a read found nothing or could not be read ("ITC EPS: FinLit's financials hold no figure for FY26 ...", "FinLit could not read
# its Global Desk right now ...", "FinLit's deals data holds no block deals ..."). When every line an answer has is such a line, it is not a
# data answer: B7's dry run (23 Dec 2026, the coordinator's (D)) graded N-fx and NEW-10 as fails where main gave the honest reply. The answer
# becomes the honest reply, with what was found missing said first.
_NOT_HELD_LINE = re.compile(r"^- (?:[^:]{0,40}: )?(?:FinLit could not read\b|FinLit's [\w&/ ]{1,40}? holds? no\b|FinLit's list of companies does not "
                            r"name\b|The Global Desk is being prepared\b|FinLit doesn't hold (?:" + "|".join(re.escape(x) for x in DESK_UNHELD) + r")|The Trading Lab, where FinLit's Order Flow\b|"
                            r"Your Equity portfolio and watchlists on FinLit are part of\b|Your (?:Equity portfolio|watchlists) on FinLit holds? no\b)")


def without_block(lines: Sequence[str], block: Sequence[str]) -> List[str]:
    """`lines` with the Learn block `block` (its "From FinLit Learn:" heading and its lines, as facts_of wrote it) taken out, and the blank line
    left before it. Pure: tested."""
    n = len(block)
    if not n:
        return list(lines)
    for i in range(len(lines) - n + 1):
        if list(lines[i:i + n]) == list(block):
            head = lines[:i]
            if head and not str(head[-1]).strip():
                head = head[:-1]
            return list(head) + list(lines[i + n:])
    return list(lines)


def off_topic_search(lines: List[str], used: List[Tuple[str, Dict[str, Any]]], reads: Sequence[Tuple[str, Dict[str, Any], Any]],
                     question: str, named: str = "") -> Tuple[List[str], List[Tuple[str, Dict[str, Any]]]]:
    """B7's dry run 3 (23 Dec 2026, the coordinator's train-23 ask): the open search's Learn block, scored on its own by the on-topic test when
    other reads sit beside it (a risk, KPI or company read). An answer of Learn lines alone goes through the whole-answer guard in no_model, as
    before; the sections of the industry the question names are built for it and are never scored. Off the question (below ON_TOPIC on every
    line, N-fx's "Leaving a few of the 1,231 trading days out ..." at 0.00), the block is left out and so is its read, so an answer left with only
    "could not read" lines becomes the honest reply. Pure apart from the guard's switch: tested."""
    if not question or any(n == "search_documents" and (a or {}).get("industry_doc") for n, a in used):
        return lines, used
    opened = [(n, a) for n, a in used if n == "search_documents"]
    if not opened or len(opened) == len(used):
        return lines, used
    for name, args, text in reads:
        if name != "search_documents" or not any(a is args or a == args for _, a in opened):
            continue
        block, _ = facts_of([(name, args, text)], question)
        if not block or not any(x.startswith("- ") for x in block):
            continue
        score = topic_score(question, "\n".join(block), named)
        if score is not None and score < _on_topic_min():
            lines = without_block(lines, block)
            used = [(n, a) for n, a in used if not (n == name and (a is args or a == args))]
    return lines, used


# The coordinator (27 Dec 2026, live on 25 Dec, the switch off as on): "Which Nifty 50 companies have reduced their debt the most over the last
# three years?" got two Learn lines on past falls of the Nifty 50; "How are mutual funds and foreign investors positioned in Indian banks this
# year?" got how a bank earns money; "Which sectors am I missing?" got "Missing the market's best days". A Learn line of the open search may go
# out only when it speaks of what was ASKED, not only of the subject named: the question's own finance words (debt; funds, foreign investors;
# sectors), or, when it has none, its own words. Nothing left on the point: the honest reply with the nearest page.
_LEARN_LINE = "(FinLit Learn:"


def asked_words(question: str, named: str = "") -> set:
    """What a question asks about, beside the subject it names: its finance words and measures (ask/ontopic), else its own words. Pure: tested."""
    from . import ontopic as O
    words = O._words(question) - O.subject_of(question) - O._NOT_SUBJECT - O._GENERIC - O._FRAME - _ASKED_STOP
    words -= {w for w in words if w.isdigit()}
    if named:
        words -= O._words(named)
    # only a MEASURE named decides (the coordinator, 27 Dec 2026): the one measure vocabulary (ask/pages.SYNONYMS), the on-topic test's
    # measures, and a sector asked for; a question that names none keeps main's reading (empty: every line may go out)
    out = {w for w in words if (w in O._MEASURES or w in _SECTOR_WORDS or _in_vocabulary(w)) and w not in _MOVEMENT}
    out |= {w for w in re.findall(r"[a-z]+", (question or "").lower()) if w in _LEADERS}
    from .pages import SYNONYMS                         # a measure said in several words ("electric vehicle", "bad loans"): its group's name
    low = " " + " ".join(re.findall(r"[a-z0-9&/-]+", (question or "").lower())) + " "
    out |= {grp[0] for grp in SYNONYMS for g in grp if " " in g and f" {g} " in low}
    if particular(question, named):                     # "sector" does not decide when the question names something more particular
        out -= _SECTOR_WORDS
    return out


# a movement is not a measure ("a slowdown in China", "rising", "cut"): with nothing measured beside it, it decides nothing
_MOVEMENT = frozenset("slowdown slowing slow slowed rise rising rose fall falling fell cut cuts cutting growth grow growing grew decline "
                      "declining increase increasing decrease drop dropping jump surge crash rally recovery impact affect".split())
# the leaders asked: a line naming the largest, the highest or who leads answers it (the coordinator: DEEP-autos)
_LEADERS = frozenset({"leader", "leaders", "lead", "leading"})
_LEADER_WORDS = ("largest", "biggest", "highest", "leads", "leader", "leaders", "leading", "top")
# a broad subject keeps no line by itself (the owner's three questions); a particular one does (China, PLI, US generics)
_BROAD = frozenset("bank banks fund funds mutual sector sectors industry industries market markets stock stocks share shares company companies "
                   "indian india economy world government it fmcg psu psus".split())   # IT, FMCG: whole sectors
_INDEX_WORDS = frozenset("nifty sensex midcap smallcap largecap bankex 50 100 200 500".split())


def particular(question: str, named: str = "") -> set:
    """The question's particular subject: its proper names and acronyms that are no index, no company it names (`named`), no broad group
    (banks, mutual funds, sectors) and no measure. Pure: tested."""
    from . import ontopic as O
    out = set(O.subject_of(question)) | {w.lower() for w in re.findall(r"\b[A-Z]{2,5}s?\b", question or "")}
    out = {w.rstrip("s") if len(w) > 3 and w.isupper() is False and w.endswith("s") else w for w in out}
    out -= _BROAD | _INDEX_WORDS | O._MEASURES | O._NOT_SUBJECT
    if named:
        out -= O._words(named) | {w.lower() for w in re.findall(r"[A-Za-z]+", named)}
    return {w for w in out if len(w) >= 2 and not _in_vocabulary(w)}


_SECTOR_WORDS = frozenset({"sector", "industry"})


def _in_vocabulary(word: str) -> bool:
    from .pages import SYNONYMS
    return any(word in grp or word + "s" in grp for grp in SYNONYMS)


_ASKED_STOP = frozenset("am is are was were be been do does did i me my we our you your they it its the a an of in on for to and or "
                        # how a question frames what it asks (a listing, a period), never what it asks about
                        "listed listing list stock stocks share shares company companies quarter quarterly year yearly month monthly "
                        "latest recent recently most least top bottom highest lowest biggest largest smallest first last over since past "
                        "one two three four five six seven eight nine ten many much more less".split())


def _same_measure(word: str, question_low: str) -> List[str]:
    """The other names of a measure the question asks, from FinLit's one measure vocabulary (ask/pages.SYNONYMS: debt = borrowings = loans;
    bad loans = NPA = stage 3), for each group the word, or a phrase of the group said in the question, belongs to."""
    from .pages import SYNONYMS
    out: List[str] = []
    for grp in SYNONYMS:
        if word in grp or any(" " in g and re.search(r"\b" + re.escape(g) + r"\b", question_low) and word in {x.rstrip("s") for x in g.split()} | set(g.split())
                              for g in grp):
            out += list(grp)
    return out


def speaks_of_asked(question: str, line: str, named: str = "") -> bool:
    """Whether a Learn line holds what the question asks (asked_words, as 5-letter stems or as another name of the same measure, on the line's
    own text, its Learn citation left out). Two measures named: either is enough (one may only be context: "Why do banks with low NPA trade at
    a higher P/B?"). True when the question asks nothing beside its subject. Pure: tested."""
    from . import ontopic as O
    asked = asked_words(question, named)
    body, _, cite = line.partition(_LEARN_LINE)
    # the citation's document and section name what the line is about ("GST collections › History"); its date and link do not
    where = re.split(r"\s·\s|,\s*finlitventures\.com", cite, maxsplit=1)[0]
    text = f"{body} {where}"
    low = " " + " ".join(re.findall(r"[a-z0-9&/-]+", text.lower())) + " "
    said = O._words(text)
    stems = {w[:5] for w in said}
    qlow = (question or "").lower()
    own = particular(question, named)                   # a line naming the question's particular subject stays, whatever measure is asked
    acr = {w for w in own if re.search(r"\b" + re.escape(w.upper()) + r"s?\b", question or "")}
    if any(re.search(r"\b" + re.escape(w.upper()) + r"s?\b", text) for w in acr) or \
            any(w in said or (len(w) >= 5 and w[:5] in stems) for w in own - acr):
        return True
    if not asked:
        return True
    if asked & _LEADERS and any(f" {w} " in low for w in _LEADER_WORDS):
        return True
    if "export" in asked and re.search(r"\bindia\b|\bindian\b", qlow) and (own or re.search(r"\b(?:chinese|china|us|american|japanese)\b", qlow)) \
            and re.search(r"\bimports?\b", low):
        return True                                     # another country's exports to India are India's imports
    for w in asked:
        if w in said or (len(w) >= 5 and w[:5] in stems):
            return True
        if len(w) >= 6 and any(len(x) >= 4 and w.startswith(x) for x in said):     # "slow" for "slowdown", "export" for "exports"
            return True
        if any(f" {g} " in low for g in _same_measure(w, qlow)):
            return True
    return False


def asked_learn_lines(lines: List[str], used: List[Tuple[str, Dict[str, Any]]], question: str,
                      named: str = "") -> Tuple[List[str], List[str]]:
    """`lines` without the open search's Learn lines that do not speak of what was asked (a Learn FAQ written for this very question stays, as
    do the sections of an industry the question names), and the lines taken out (for the honest reply's nearest page). Pure: tested."""
    if (os.environ.get(ON_TOPIC_ENV) or "on").strip().lower() == "off":
        return list(lines), []                 # the on-topic guard's switch turns this check off too
    if not question or not any(n == "search_documents" and not (a or {}).get("industry_doc") for n, a in used) or faq_answers(question, lines):
        return list(lines), []
    out: List[str] = []
    gone: List[str] = []
    for x in lines:
        if x.startswith("- ") and _LEARN_LINE in x and not speaks_of_asked(question, x, named):
            gone.append(x)
            continue
        out.append(x)
    if not gone:
        return list(lines), []
    return _tidy_learn(out), gone


def _tidy_learn(out: List[str]) -> List[str]:
    """A "From FinLit Learn:" heading with nothing left under it goes, and so do trailing blank lines."""
    tidy: List[str] = []
    for i, x in enumerate(out):
        if x == "From FinLit Learn:" and not any(y.startswith("- ") for y in out[i + 1:i + 2] or [""]):
            continue
        tidy.append(x)
    while tidy and not tidy[-1].strip():
        tidy.pop()
    return tidy


def names_particular(question: str, line: str, named: str = "") -> bool:
    """Whether a line names the question's particular subject (particular(): "China" in "the People's Bank of China", "RBI", "CBAM"), its Learn
    cite left out; True when the question names none. A hyphened name stays whole ("G-secs"), a plural reads as its singular. Pure: tested."""
    want = particular(question, named)
    if not want:
        return True
    body = line.partition(_LEARN_LINE)[0].lower()
    toks = set()
    for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", body):
        for x in (w, w.replace("-", "")) + tuple(w.split("-")):
            toks |= {x, x[:-1] if len(x) > 3 and x.endswith("s") else x}
    return any(w in toks or w.replace("-", "") in toks or (w[:-1] if len(w) > 3 and w.endswith("s") else w) in toks for w in want)


def particular_lead(lines: List[str], used: List[Tuple[str, Dict[str, Any]]], question: str,
                    named: str = "") -> Tuple[List[str], List[str]]:
    """The coordinator (27 Dec 2026, WRITER's run of the composed answers): the answer's first line must speak of what was asked. When the
    question names a particular subject and the line that would lead (explain.answer_line) is an open-search Learn line that does not name it
    ("How is the People's Bank of China easing policy?" led by the RBI's small-finance-bank rules), the open search's Learn lines that do not name
    it are left out: one that names it then leads, and with none left the reply is the honest one with the nearest page. A Learn FAQ written for
    this very question, an industry the question names, a lead that names the subject, and an answer whose other reads (the driver library,
    a card) name it are left as they are. Returns (lines, taken out).
    Pure apart from the on-topic switch: tested."""
    if (os.environ.get(ON_TOPIC_ENV) or "on").strip().lower() == "off":
        return list(lines), []
    if not question or not any(n == "search_documents" and not (a or {}).get("industry_doc") for n, a in used) or faq_answers(question, lines):
        return list(lines), []
    from .explain import answer_line
    lead = answer_line(lines)
    if lead is None or _LEARN_LINE not in lead or names_particular(question, lead, named):
        return list(lines), []
    if any(x.startswith("- ") and _LEARN_LINE not in x and not _NOT_HELD_LINE.match(x) and names_particular(question, x, named) for x in lines):
        return list(lines), []                 # another read (the driver library, a card) already speaks of the subject: its lines answer
    gone = [x for x in lines if x.startswith("- ") and _LEARN_LINE in x and not names_particular(question, x, named)]
    return _tidy_learn([x for x in lines if x not in gone]), gone


# A known looseness, noted at the coordinator's word (27 Dec 2026), no change now: asked_words (#2785) reads "debt" in "equity and debt
# mutual funds" as the debt measure, so a Learn line on fund taxation must say "debt" to stay; a real tax page does ("debt fund gains").
# The coordinator (27 Dec 2026, MFD-23: "How are equity and debt mutual funds taxed now?" answered with fund flows): a closed list of asked
# attributes. When the question asks one and no line read speaks of it, the reply is the honest one with the nearest page. Literal words,
# bounded gaps (CodeQL).
ATTRIBUTES: Tuple[Tuple[str, Any, Any], ...] = tuple((k, re.compile(a, re.I), re.compile(s, re.I)) for k, a, s in (
    ("tax", r"\btax(?:ed|es|ing|ation|able)?\b|\btds\b|\bcapital gains?\b|\bstcg\b|\bltcg\b",
     r"\btax(?:ed|es|ing|ation|able)?\b|\btds\b|\bcapital gains?\b|\bstcg\b|\bltcg\b|\bslab\b|\bindexation\b|\blev(?:y|ies)\b|\bdut(?:y|ies)\b|"
     r"\btariffs?\b|\bcharges?\b"),
    ("fee", r"\bfees?\b|\bcharges\b|\b(?:a|the|any|what) charge\b|\bcommissions?\b|\bbrokerage\b|\bexpense ratios?\b",
     r"\bfees?\b|\bcharges?\b|\bcommissions?\b|\bbrokerage\b|\bexpense ratios?\b|\bter\b|\bload\b"),
    ("lock-in", r"\block[- ]?in\b|\blocked in\b", r"\block[- ]?in\b|\blocked in\b|\bcannot (?:be )?(?:sold|redeemed|withdrawn)\b"),
    ("lot size", r"\blot sizes?\b|\bcontract sizes?\b", r"\blot sizes?\b|\bcontract sizes?\b|\blots?\b"),
    ("minimum investment", r"\bminimum (?:investment|amount|sip|ticket|subscription)\b|\bmin(?:imum)? to invest\b|\binvest at least\b",
     r"\bminimum\b|\bat least ₹|\bat least rs\b"),
    ("eligibility", r"\beligib(?:le|ility)\b|\bwho can (?:open|invest|apply|buy|hold)\b|\bcan an? (?:nri|minor|huf|company)\b",
     r"\beligib(?:le|ility)\b|\bonly (?:residents?|individuals?|nris?|indians?)\b|\bcan (?:open|invest|apply|buy|hold)\b|\bnot allowed\b|\bmay (?:open|invest|apply)\b"),
    ("penalty", r"\bpenalt(?:y|ies)\b|\bpenali[sz]e[ds]?\b", r"\bpenalt(?:y|ies)\b|\bpenali[sz]e[ds]?\b|\bfined?\b"),
))


_CLAUSE = re.compile(r", and |\band (?:is|are|was|what|how|does|do|did|can|which|who|when|where|why)\b|\? ", re.I)


def asked_attribute(question: str) -> Optional[str]:
    """The attribute of the closed list (ATTRIBUTES) a question asks for, else None. When the attribute is only a later part of a question that
    asks something else first ("How do I switch to a direct plan, and is it taxed?"), None: its other part may be answered. Pure: tested."""
    q = " ".join((question or "").split())[:400]
    parts = [p for p in _CLAUSE.split(q) if p.strip()]
    for k, ask, _ in ATTRIBUTES:
        if not ask.search(q):
            continue
        if len(parts) > 1 and not ask.search(parts[0]):
            return None
        return k
    return None


def attribute_unheld(lines: List[str], used: List[Tuple[str, Dict[str, Any]]], question: str) -> Tuple[List[str], List[str]]:
    """When the question asks an attribute of the closed list and no line read speaks of it, every point goes (the honest reply follows, with
    the nearest page of the Learn lines taken out); else the lines as they are. Only an answer of the open search's reads; the switch as for
    the other on-topic checks. Returns (lines, taken out). Pure apart from the switch: tested."""
    if (os.environ.get(ON_TOPIC_ENV) or "on").strip().lower() == "off":
        return list(lines), []
    if not question or not any(n == "search_documents" and not (a or {}).get("industry_doc") for n, a in used):
        return list(lines), []
    key = asked_attribute(question)
    if key is None:
        return list(lines), []
    speaks = next(s for k, _, s in ATTRIBUTES if k == key)
    points = [x for x in lines if x.startswith("- ") and not _NOT_HELD_LINE.match(x)]
    if not points or any(speaks.search(x.partition(_LEARN_LINE)[0]) for x in points):
        return list(lines), []
    from ..learn.search import is_asked
    if any((faq_question_of(x) or "") and is_asked(question, faq_question_of(x) or "") for x in points):
        return list(lines), []                  # REG-14: the FAQ written for this very question answers it, in whatever words (the coordinator, 17:48)
    return [x for x in lines if not x.startswith("- ") or _NOT_HELD_LINE.match(x)], points


# WRITER's cause A (27 Dec 2026, the 204 composed answers read by hand): a sector report's own glossary block ("› The terms used here") led a
# general question ("What is the term premium?" led by General Insurance's terms; "How do repo cuts reach home-loan rates?" by Housing Finance
# Company's). Such a block leads only a question that names its sector.
_TERMS_HERE = re.compile(r"\(FinLit Learn: ([^›()]{2,80}?) › The terms used here\b")
_SECTOR_GENERIC = {"company", "companies", "products", "product", "services", "service", "other", "and", "the", "related", "allied"}


def no_bare_header(lines: Sequence[str]) -> List[str]:
    """A "From FinLit Learn:" header with no line under it goes, and a blank line left at the end with it. Pure: tested."""
    out = list(lines)
    keep = []
    for i, x in enumerate(out):
        if x.strip() == "From FinLit Learn:":
            nxt = next((y for y in out[i + 1:] if y.strip()), "")
            if not nxt.startswith("- "):
                continue
        keep.append(x)
    while keep and not keep[-1].strip():
        keep.pop()
    return keep


def after_failed_read(lines: List[str]) -> List[str]:
    """After "FinLit could not read the Nifty Bank's valuation right now", a sector report's glossary block ("12 terms used in this report")
    is no answer: it goes (the coordinator's #2900 list). Pure: tested."""
    failed = next((x for x in lines if x.startswith("- FinLit could not read the ")), None)
    if failed is None:
        return list(lines)
    m = re.search(r"\bso no ([^\s,;]{1,20}) is given\b", failed)
    measure = m.group(1) if m else ""
    keep = lambda x: x is failed or not x.startswith("- ") or (bool(measure) and not _TERMS_HERE.search(x)          # noqa: E731
                                                                and re.search(r"(?<![\w/])" + re.escape(measure) + r"(?![\w/])", x[:_cite_at(x)]))
    out = [x for x in lines if keep(x)]
    return [x for i, x in enumerate(out) if not (x.strip() == "From FinLit Learn:" and not any(y.startswith("- ") for y in out[i + 1:]))]


def _sector_named(question: str, sector: str) -> bool:
    q = {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", (question or "").lower())}
    words = {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", sector.lower())} - _SECTOR_GENERIC
    return any(len(w) >= 4 and w in q for w in words)


def sector_terms_lead(lines: List[str], used: List[Tuple[str, Dict[str, Any]]], question: str, named: str = "") -> Tuple[List[str], List[str]]:
    """When the line that would lead is a sector report's glossary block whose sector the question does not name, every such block of a sector
    not named goes: another line leads, or the honest reply follows with the nearest page. A question naming a company is left as it is (the
    block may be its sector's: the coordinator's "or a company in it"). Returns (lines, taken out). Pure apart from the on-topic switch:
    tested."""
    if (os.environ.get(ON_TOPIC_ENV) or "on").strip().lower() == "off":
        return list(lines), []
    if not question or named.strip() or not any(n == "search_documents" and not (a or {}).get("industry_doc") for n, a in used):
        return list(lines), []
    from .explain import answer_line
    lead = answer_line(lines)
    m = _TERMS_HERE.search(lead or "")
    if not m or _sector_named(question, m.group(1)):
        return list(lines), []
    gone = [x for x in lines if x.startswith("- ") and (t := _TERMS_HERE.search(x)) and not _sector_named(question, t.group(1))]
    return _tidy_learn([x for x in lines if x not in gone]), gone


class _OnlyNotHeld(Exception):
    """Raised inside no_model when every line says a read found nothing or could not be read: the honest reply, with those lines first."""


_FAQ_OF = re.compile(r"Questions people ask › ([^·()]{3,250}?[?.])\s{0,3}(?:·|\))")   # BND-18 asks with a full stop


_HELD_FIGURE = re.compile(r"\d[\d,.]*\s?(?:%|×|crore|lakh|billion|million|trillion|years?|months?|days?|bp|basis points|per cent)|"
                          r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s(?:years?|months?|days?|working days)\b|"
                          r"[₹$€£]\s?\d|\b\d{1,2}\s(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s\d{4}\b")


_PERIOD_WORD = re.compile(r"\b(lock-in|lock in|holding|notice|waiting|cooling-off|vesting|grace) (?:period|duration|term)\b", re.I)
_HOW_LONG = re.compile(r"^\s{0,3}how long (is|are) ", re.I)


def period_plain(question: str) -> str:
    """"period" beside "lock-in" (and "how long is") names no subject of its own (the coordinator, 28 Dec 2026, #2905): "What is the ELSS
    lock-in period?" and "How long is the ELSS lock-in?" read as "What is the ELSS lock-in?". Any other question as it is. Pure: tested."""
    q = _PERIOD_WORD.sub(r"\1", str(question or ""))
    return _HOW_LONG.sub(lambda m: "What " + m.group(1) + " the " if not re.match(r"the\b", q[m.end():], re.I) else "What " + m.group(1) + " ", q)


def held_answer(lines: Sequence[str], question: str) -> List[str]:
    """The coordinator (28 Dec 2026, #2873 review, point 2, rule i): when the lead rules have left nothing, the reply's own lines are read
    before any "not held" is said. The line whose sentence holds the most of what was asked with a figure or a date (answergeneral.held_score;
    any sentence of an FAQ's answer) leads, the other lines that hold it after it; [] when none does, and the honest reply follows as before.
    Pure: tested."""
    from .answergeneral import held_score
    from .asksubject import head_noun, holds_head
    question = period_plain(question)
    head = head_noun(question)

    rule = measure_rule(question)

    def score(x: str) -> int:              # an FAQ whose own question names the asked head needs no figure: its answer explains it
        asks = faq_question_of(x)
        if rule is not None and not measure_said(rule, x[2:_cite_at(x)]):
            return 0                       # the asked verb or measure is not in it (point 3)
        if asks and _COUNT_ASK.match(asks) and re.match(r"^\s{0,3}what(?:'s|\s(?:is|are))\b", question or "", re.I):
            return 0                       # "What is X?" is never answered by how many X (point E)
        return held_score(question, x[2:_cite_at(x)], x[_cite_at(x):], bool(asks) and (not head or holds_head(asks, head)))
        # with no head noun ("What does a rate cut do to my home loan EMI?") an FAQ that speaks of the subject in the asked words stands

    facts = [x for x in lines if x.startswith("- ") and not x.rstrip().endswith(":") and not _NOT_HELD_LINE.match(x)]
    scored = [(score(x), -i, x) for i, x in enumerate(facts)]
    scored = [t for t in scored if t[0]]
    if not scored:
        return []
    lead = max(scored)[2]                                  # the line that holds the most of it

    def about(x: str) -> bool:
        return bool(score(x))

    rest = [x for x in facts if x is not lead and about(x)]
    top = [x for x in lines if not x.startswith("- ")][:1]
    return (top if top and top[0].rstrip().endswith(":") else []) + [lead] + rest


@functools.lru_cache(maxsize=1)
def _pack_faqs() -> Tuple[Tuple[str, str, str, str, str], ...]:
    """(title, path, as of, question, answer) of every FAQ pair in the Learn pack's free sections, read once: a paid section is never read
    here, where the member's plan is not known."""
    from ..learn import pack
    from .cards import faq_pairs
    out = []
    seen = set()
    try:
        for doc_id, view in sorted(pack.keys(), key=lambda k: k[1] != "quick"):
            d = pack.doc(doc_id, view) or {}
            for sec in d.get("sections") or []:
                if str(sec.get("access") or "free") != "free":
                    continue
                for q, a in faq_pairs(str(sec.get("body_html") or "")):
                    if (doc_id, q) in seen:
                        continue
                    seen.add((doc_id, q))
                    out.append((str(d.get("title") or ""), str(d.get("path") or ""), str(d.get("as_of") or ""), q, a))
    except Exception:  # noqa: BLE001
        log.warning("ask ladder: the Learn pack's FAQs could not be read", exc_info=True)
    return tuple(out)


@functools.lru_cache(maxsize=1)
def _spelled_out() -> Dict[str, str]:
    """An acronym the Glossary spells out in its own words ("securities transaction tax (STT)"), lower case, by the acronym."""
    from .pages import glossary_terms
    out: Dict[str, str] = {}
    for t in glossary_terms():
        for m in re.finditer(r"((?:[A-Za-z-]+\s){1,5})\(([A-Z]{2,6})\)", " ".join(str(t.get(k) or "") for k in ("term", "meaning", "how"))):
            ws, ac = m.group(1).split(), m.group(2)
            pick = ws[-len(ac):]
            if len(pick) == len(ac) and "".join(w[0] for w in pick).upper() == ac:
                out.setdefault(ac, " ".join(pick).lower())
    return out


_FIGURE_JUDGED = re.compile(r"^\s{0,3}is an? ([a-z][a-z/&' -]{0,30}?) of (?:₹\s?)?[\d.,]{1,12}(?:%| times| x)?\s(?:too |very |really )?"
                            r"(high|low|expensive|cheap|bad|good|big|small)\s{0,2}\?$", re.I)
_SIDE_JUDGED = re.compile(r"^\s{0,3}(?:is|are) (?:an? )?(high|low|higher|lower) ([a-z][a-z/&' -]{0,30}?)(?: ratios?)?\s(good|bad|better|worse)\s{0,2}\?$", re.I)
_DIFF_ASKED = re.compile(r"\bdifference between (?:an? |the )?([A-Za-z0-9+&/ -]{1,30}?) and (?:an? |the )?([A-Za-z0-9+&/ -]{1,30}?)\s{0,2}\?$|"
                         r"^\s{0,3}how (?:is|are|does|do) (?:an? |the )?([A-Za-z0-9+&/ -]{1,30}?) (?:different from|differ from|unlike) (?:an? |the )?"
                         r"([A-Za-z0-9+&/ -]{1,30}?)\s{0,2}\?$|"
                         r"^\s{0,3}(?:an? |the )?([A-Za-z0-9+&/-][A-Za-z0-9+&/ -]{0,29}?) (?:vs\.?|versus) (?:an? |the )?([A-Za-z0-9+&/ -]{1,30}?)\s{0,2}\??$", re.I)


def _asks_what(row_q: str, side: str) -> Optional[str]:
    """For a row's question "What is <side> ...?": "" when it asks exactly the side ("What is T+0?", "What is an ETF, and ..."), the one
    word after it when that names its kind ("What is T+0 settlement?" -> "settlement"), None for any other question. String work only:
    the side comes from the question, so no pattern is built from it. Pure."""
    q = " ".join(str(row_q or "").lower().split())
    m = re.match(r"^what (?:is|are) (?:an? |the )?", q)
    want = " ".join(str(side or "").lower().split())
    if not m or not want or not q[m.end():].startswith(want):
        return None
    rest = q[m.end() + len(want):]
    if rest[:1] in ("?", ",") or rest.startswith(" and "):
        return ""
    k = re.match(r"^ ([a-z]{3,20})(?:\?|,| and )", rest)
    return k.group(1) if k else None


def diff_sides(question: str) -> Tuple[str, str]:
    """The two things a difference asks about, or ("", ""). Pure: tested."""
    m = _DIFF_ASKED.search(str(question or ""))
    if not m:
        return "", ""
    got = [g for g in m.groups() if g]
    return (got[0].strip(), got[1].strip()) if len(got) == 2 else ("", "")


def _glossary_line(side: str) -> List[str]:
    """The Glossary's meaning of the side, as a Learn-style line with its cite, when the Glossary names it exactly; else []."""
    from .general import meaning_of
    t = meaning_of(side)
    if not t:
        return []
    term, meaning = str(t.get("term") or side).strip(), " ".join(str(t.get("meaning") or "").split())
    slug = str(t.get("id") or "").strip()
    return [f"- {term}: {meaning} (FinLit Glossary: {term}, finlitventures.com/glossary/{slug})"] if slug and meaning else []


_TWO_PARTS = re.compile(r"^\s{0,3}what (?:is|are) (?:an? |the )?([A-Za-z][A-Za-z0-9/&() -]{1,40}?),? and (why|how) (.{3,80}?)\s{0,2}\?$", re.I)
_PART_SKIP = {"it", "they", "them", "its", "does", "do", "did", "is", "are", "the", "a", "an", "rbi", "use", "uses", "used", "matter", "matters",
              "work", "works", "important", "need", "needs", "banks", "bank", "government", "india", "sebi", "change", "changes"}


def second_part(lines: Sequence[str], question: str) -> List[str]:
    """#2900 (the coordinator, 29 Dec 2026, point 5): "What is the CRR and why does the RBI use it?" answers both parts or names the second as
    not held. When no line speaks of the second part, the Glossary's own "why it matters" (or "how it works") for the term asked is added under
    it, cited; with none, the first line says which part is not held ("FinLit doesn't hold an answer on why the RBI uses the CRR."). Any
    other question, or a second part a line already answers: as it is. Pure apart from the Glossary: tested."""
    m = _TWO_PARTS.match(" ".join(str(question or "").split()))
    facts = [x for x in lines if x.startswith("- ")]
    if not m or not facts:
        return list(lines)
    from .general import meaning_of
    from .asksubject import stem
    term, wh, rest = m.group(1).strip(), m.group(2).lower(), m.group(3)
    want = {stem(w) for w in re.findall(r"[a-z]{3,}", rest.lower()) if w not in _PART_SKIP}
    said = lambda x: {stem(w) for w in re.findall(r"[a-z]{3,}", x.lower())}     # noqa: E731
    because = re.compile(r"\b(?:because|so that|in order to|to (?:control|cut|raise|keep|manage|curb|absorb|release)|alters?|helps?|lets?)\b", re.I) \
        if wh == "why" else re.compile(r"\b(?:by|through|works?|when|each|for example)\b", re.I)
    t = meaning_of(term)
    names = [n.lower() for n in [term, re.sub(r"\s?\([^)]{1,40}\)", "", str((t or {}).get("term") or "")), *((t or {}).get("aliases") or [])] if n.strip()]
    holds = lambda x: any(_at_words(x, n) for n in names)    # noqa: E731  (the term itself, as words: no pattern built from it)
    if any(because.search(x[2:_cite_at(x)]) and holds(x[2:_cite_at(x)]) and (not want or want & said(x[2:_cite_at(x)])) for x in facts[1:]) or \
            any((faq_question_of(x) or "").lower().startswith(wh + " ") for x in facts) or \
            any(" ".join((faq_question_of(x) or "").split()).lower() == " ".join(question.split()).lower() for x in facts):
        return list(lines)                         # (a row asked word for word answers all of itself)
    reason = " ".join(str((t or {}).get("why" if wh == "why" else "how") or "").split())
    if t and reason and t.get("id") and wh == "why":
        return list(lines)                         # the composer adds the Glossary's meaning with its "why it matters": the second part
    if t and reason and t.get("id"):
        name = str(t.get("term") or term)
        head = "Why it matters" if wh == "why" else "How it works"
        return list(lines) + [f"- {head}: {reason} (FinLit Glossary: {name}, finlitventures.com/glossary/{t['id']})"]
    from .answergeneral import part_line
    gap = part_line(f"{wh} {rest}", question)
    first = facts[0]
    cut = _cite_at(first)
    body = first[:cut].rstrip()
    return [(body + ("" if body.endswith((".", "?", "!")) else ".") + " " + gap + first[cut:]) if x == first else x for x in lines]


_ENTITLED = re.compile(r"\b(?:buy|own|hold)\b[^?.]{0,40}\b(?:get|receive|qualify for|be eligible for|be entitled to)\b[^?.]{0,15}"
                       r"\b(?:dividends?|bonus(?: shares?)?|rights)\b", re.I)
_FOREIGN_FLOW = re.compile(r"\b(?:FIIs?|FPIs?|foreign (?:portfolio |institutional )?investors?)\b[^?]{0,30}\b(?:buy|bought|sell|sold|invest(?:ed)?)\b", re.I)
_FILLER = {"happens", "happen", "need", "needs", "want", "wants", "should", "too", "really", "exactly", "take", "takes", "long"}
_TIMING_ASKED = re.compile(r"^\s{0,3}(?:how (?:long|soon|quickly)|when)\b", re.I)
_SAME_THING = {"refund": ("unblock", "unblocked")}          # an IPO's unallotted money is unblocked: that is its refund


def _faq_rows(pred) -> List[Tuple[str, str, str, str, str]]:
    return [f for f in _pack_faqs() if pred(f[3])]


def _row_line(f: Tuple[str, str, str, str, str], sent: Optional[str] = None) -> List[str]:
    title, path, as_of, q, a = f
    first = sent or next(iter(sentences(a, "A-Z₹0-9", ".!?")), "")
    return _pack_line((title, path, as_of, q, first)) if first and len(first) <= 400 else []


_WHOLE_ASKED = re.compile(r"^\s{0,3}(?:how (?:big|large) is|what is the size of|how much does) (?:india(?:'s|\u2019s)|the indian) (?:economy|gdp)\b", re.I)
_WHOLE_SAID = re.compile(r"^(?:india(?:'s|\u2019s)\s(?:nominal\s|real\s)?(?:gdp|economy)|(?:the\s)?(?:indian\s)?economy|(?:nominal\s|real\s)?gdp)\b", re.I)


_PER_HEAD_ASKED = re.compile(r"\b(GDP|income|GNI) per (capita|head|person)\b", re.I)


def whole_needed(lines: Sequence[str], question: str) -> List[str]:
    """#2900 n1 (the coordinator, 28 Dec 2026): "How big is India's economy?" is answered only by a line whose subject is the economy or its
    GDP; a part's figure (services' GVA) never stands for the whole asked, so it goes and the honest reply follows. Any other question: the
    lines as they are. Pure: tested."""
    if not _WHOLE_ASKED.match(str(question or "")):
        return list(lines)
    return [x for x in lines if not x.startswith("- ") or _WHOLE_SAID.match(re.sub(r"^\*\*[^*]{1,300}\*\*\s", "", x[2:]).strip())]


def asked_clause_first(lines: Sequence[str], question: str) -> List[str]:
    """#2900 p: in the lead line, clauses joined by "; ", the clause that holds what was asked comes first when the first does not ("What is
    India's forex reserve?": "Reserves were $698.59 bn on 4 Dec ...; the rupee was at ₹92.70 ..."). Words unchanged but for the two
    clauses' first letters. Any other line: as it is. Pure: tested."""
    from .answergeneral import asked_words_of
    out = list(lines)
    i = next((k for k, x in enumerate(out) if x.startswith("- ")), None)
    if i is None:
        return out
    x = out[i]
    at = _cite_at(x)
    bold = re.match(r"^- (\*\*[^*]{1,300}\*\*\s)?", x)
    lead, body, cite = x[:bold.end()], x[bold.end():at].strip(), x[at:]
    parts = body.split("; ")
    asked = {w[:5] for w in asked_words_of(question) if len(w) > 2}
    if len(parts) < 2 or not asked or re.search(r"[.!?]\s[A-Z0-9₹]", parts[0]) or re.search(r"\bdoing\b", str(question or ""), re.I):
        return out                                 # within the first sentence only; "How is X doing?" keeps its page's order
    holds = lambda t: bool(asked & {w[:5] for w in re.findall(r"[a-z]{3,}", t.lower())})       # noqa: E731
    if holds(parts[0]):
        return out
    k = next((j for j, t in enumerate(parts) if j and holds(t)), None)
    if k is None:
        return out
    first, moved = parts[0], parts[k].rstrip(".")
    first = first[:1].lower() + first[1:] if re.match(r"^The\s", first) else first
    rest = [first if j == 0 else t for j, t in enumerate(parts) if j != k]
    rest[-1] = rest[-1].rstrip(".") + "."
    out[i] = lead + "; ".join([moved[:1].upper() + moved[1:], *rest]) + (" " + cite.lstrip() if cite else "")
    return out


_TERM_SAID = re.compile(r"^(?:\*\*[^*]{1,300}\*\*\s)?([A-Z][A-Za-z0-9&/+-]{1,20}(?:\s[A-Za-z0-9&/+()-]{1,20}){0,4}?)(?::\s| is | are | means )")


def other_term_off(lines: Sequence[str], question: str) -> List[str]:
    """#2900 d: "What does a negative cash flow mean?" asks a meaning; a line that gives another term's meaning ("XIRR is the yearly rate
    ...") answers something else and goes. A line naming any asked word in its term stays. Any other question: as it is. Pure: tested."""
    from .answergeneral import asked_words_of
    if not _MEANING_ASKED.match(str(question or "")):
        return list(lines)
    asked = {p[:5] for w in asked_words_of(question) for p in w.split("-") if len(p) > 2}
    if not asked:
        return list(lines)
    def other(x: str) -> bool:
        m = _TERM_SAID.match(x[2:].strip()) if x.startswith("- ") else None
        return bool(m) and not asked & {w[:5] for w in re.findall(r"[a-z0-9]{2,}", m.group(1).lower())}
    out = [x for x in lines if not other(x)]
    return out if any(x.startswith("- ") for x in out) or not any(x.startswith("- ") for x in lines) else [x for x in out if not x.startswith("- ")]


_SECTOR_RANKED = re.compile(r"^\s{0,3}(?:which|what|who) (?:are|is) (?:the )?(?:biggest|largest|top|leading|main)(?: \d{1,2})? ([A-Za-z&/ -]{2,40}?) "
                            r"(?:companies|firms|stocks|players|makers|lenders|banks)\b", re.I)
_NOT_SECTOR = {"listed", "indian", "india", "the", "of", "in", "and"}
_SECTOR_SAID = {"it": ("information technology", "software", "computers"), "fmcg": ("fast moving consumer goods",),
                "pharma": ("pharmaceuticals", "pharmaceutical"), "auto": ("automobile", "automobiles")}


def own_sector_only(lines: Sequence[str], question: str) -> List[str]:
    """#2900 b: "Which are the biggest IT companies in India?" is answered from the IT page or not at all: a line from another sector's page
    (BHEL's order backlog) goes, and the honest reply follows when none is left. Any other question: as it is. Pure: tested."""
    m = _SECTOR_RANKED.match(str(question or ""))
    if not m:
        return list(lines)
    words = [w for w in re.findall(r"[A-Za-z&]{2,}", m.group(1)) if w.lower() not in _NOT_SECTOR]
    if not words:
        return list(lines)
    def own(x: str) -> bool:
        url = re.search(r"finlitventures\.com/learn/sectors/([a-z0-9/-]{2,200})", x)
        where = " ".join([_learn_page_of(x), faq_question_of(x) or "", (url.group(1).replace("-", " ").replace("/", " ") if url else "")])
        toks = re.findall(r"[A-Za-z&]+", where)
        low = " " + " ".join(t.lower() for t in toks) + " "
        def said(w: str) -> bool:                      # word sets only: no pattern is built from the question's words
            if w.isupper():
                hit = w in toks
            else:
                hit = any(t.lower() == w.lower() or (t.lower().startswith(w.lower()) and len(t) - len(w) <= 3) for t in toks)
            return hit or any(f" {f} " in low for f in _SECTOR_SAID.get(w.lower(), ()))
        return all(said(w) for w in words)
    out = [x for x in lines if not x.startswith("- ") or own(x)]
    return out if any(x.startswith("- ") for x in out) else [x for x in out if not x.startswith("- ")]


_SILVER_ASKED = re.compile(r"\bsilver(?:'s)? (?:prices?|rates?)\b|\bprices? of silver\b|\bhow (?:is|are) silver\b|\bsilver (?:doing|moving)\b", re.I)
_SILVER_MOVE = re.compile(r"\bIn ((?:January|February|March|April|May|June|July|August|September|October|November|December) (?:19|20)\d{2}) [^;]{0,60}?"
                          r"\b(fell|rose)\b[^;]{0,30}? from ([A-Z][a-z]{2,8}) and silver (about |nearly |almost )?(\d{1,3}(?:\.\d{1,2})?)%(\s\([^()]{2,120}\))?")


def silver_lines(question: str) -> Optional[Tuple[Optional[str], List[str]]]:
    """#2900 (the coordinator, 29 Dec 2026): "How are silver prices doing?" opens with a whole sentence naming silver and its newest held
    move, with its date ("Silver fell about 17% in November 2026 from October (World Bank Pink Sheet, ...)."), cited to its page; when no move
    is held, (the gap "FinLit doesn't hold a silver price.", what drives silver's price). None for a question not about silver's price or a
    company's silver. Pure apart from the pack: tested."""
    q = " ".join(str(question or "").split())
    if not _SILVER_ASKED.search(q) or re.search(r"\b(?:company|companies|share|shares|stock|profit|revenue|Hindustan Zinc|Vedanta)\b", q, re.I):
        return None
    moves, drivers = [], []
    for f in _pack_faqs():
        for sent in sentences(f[4], "A-Z₹0-9", ".!?"):
            m = _SILVER_MOVE.search(sent)
            if m:
                about = m.group(4) or ""
                said = f"Silver {m.group(2)} {about}{m.group(5)}% in {m.group(1)} from {m.group(3)}{m.group(6) or ''}."
                moves.append((_dt.datetime.strptime(m.group(1), "%B %Y"), f, said))
            elif re.match(r"^Silver is\b", sent) and re.search(r"\bprice\b", sent):
                drivers.append((f, sent))
    plain = lambda f, t: [re.sub(r"^- \*\*[^*]{1,300}\*\*\s", "- ", x) for x in _row_line(f, t)[1:]]    # noqa: E731  no FAQ frame
    if moves:
        _, f, said = max(moves, key=lambda x: x[0])
        why = plain(*drivers[0]) if drivers else []                                # then what drives silver's price
        return None, ["From FinLit Learn:", *plain(f, said), *why]
    if drivers:
        return "FinLit doesn't hold a silver price.", ["From FinLit Learn:", *plain(*drivers[0])]
    return "FinLit doesn't hold a silver price.", []


_CHART_READ = re.compile(r"^(?:\*\*[^*]{1,300}\*\*\s)?(?:an?|the) (?:rising|falling|higher|lower|steeper|flat(?:ter)?|upward|downward)\s(?:[a-z-]{1,15}\s){0,3}"
                         r"(?:line|bar|bars|curve|chart|slope)s?\s(?:means|shows|tells)\b|^(?:\*\*[^*]{1,300}\*\*\s)?(?:read|how to read) (?:the|this) chart\b", re.I)
_SERIES_MEASURES = re.compile(r"^(?:\*\*[^*]{1,300}\*\*\s)?(?:this|the) (?:series|index|indicator|measure|chart|table)\s(?:measures|tracks|shows how)\b", re.I)
_LABEL_FRAGMENT = re.compile(r"^(?:\*\*[^*]{1,300}\*\*\s)?(?:what to (?:compare|watch|read|check|look for)|how to read|watch|note|read|why it matters)\s?:\s", re.I)
_NEXT_LABEL = re.compile(r"^- Next: the next ([a-z]{2,20}(?: [a-z]{2,20})?) on ", re.I)
_CONTROL_ASKED = re.compile(r"^\s{0,3}how (?:does|do|can|will) (?:the |an? )?([A-Za-z][A-Za-z' ]{1,30}?) (?:control|manage|fight|curb|tame|bring down|"
                            r"keep (?:down|in check)|stabili[sz]e|defend)\b", re.I)
_MECHANISM = re.compile(r"\b(?:by|through|using|uses|use of|raises?|raising|cuts?|cutting|sets?|setting|changes?|changing|buys?|sells?|lends?|"
                        r"tools?|levers?|operations)\b", re.I)


def never_leads(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """#2900 (the coordinator, 29 Dec 2026, point 3): some lines never lead a reply: how to read a chart ("A rising cumulative line means ..."),
    what a series measures, a label's fragment ("What to compare: ..."), and, for "How does X control Y?", a line that is not X doing it (a
    country's position). Such a line moves behind the first one that can lead; with none, (the lines kept, those taken), so the honest
    reply follows with their pages. "Next: the next meeting on ..." reads "The next meeting is on ...". Pure: tested."""
    out = [_NEXT_LABEL.sub(lambda m: f"- The next {m.group(1)} is on ", x) if x.startswith("- ") else x for x in lines]
    ctl = _CONTROL_ASKED.match(" ".join(str(question or "").split()))
    doer = {w.lower() for w in re.findall(r"[A-Za-z]{2,}", ctl.group(1))} - {"the", "an"} if ctl else set()

    def cannot(x: str) -> bool:
        body = x[2:_cite_at(x)].strip()
        if _CHART_READ.match(body) or _LABEL_FRAGMENT.match(body) or _SERIES_MEASURES.match(body):
            return True
        if doer:                                   # "How does the RBI control inflation?": the RBI doing it, by a means
            said = {w.lower() for w in re.findall(r"[A-Za-z]{2,}", re.sub(r"^\*\*[^*]{1,300}\*\*\s", "", body))}
            return not (doer & said and _MECHANISM.search(body))
        return False
    facts = [x for x in out if x.startswith("- ")]
    good = [x for x in facts if not cannot(x)]
    if not facts or (facts and facts[0] in good):
        return out, []
    if not good:
        return [x for x in out if not x.startswith("- ")], facts
    first = out.index(good[0])
    lead = out.index(facts[0])
    return out[:lead] + [good[0]] + [x for i, x in enumerate(out[lead:], lead) if i != first], []


def sector_largest_line(question: str) -> Optional[str]:
    """#2900 (the coordinator, 29 Dec 2026, point 1): "What are the largest pharma companies in India?" is answered by the sector page's own
    table by market value: its Companies section's lead ("Sun Pharmaceutical Industries is the largest at ₹4.63 lakh Cr, 15% of the group's
    value; the top five hold 40%."), which every plan is shown, cited to it. The page is found as page_lead_line finds a sector's page; the
    same for every sector. None for any other question or no such page. Pure over the pack: tested."""
    m = _SECTOR_RANKED.match(" ".join(str(question or "").split()))
    if not m:
        return None
    words = [w for w in re.findall(r"[A-Za-z&]{2,}", m.group(1)) if w.lower() not in _NOT_SECTOR]
    said = " ".join({"it": "information technology", "fmcg": "moving consumer goods"}.get(w.lower(), w) for w in words)
    if not words or not re.search(r"[a-z]{3,}", said.lower()):
        return None
    line = page_lead_line(f"How is the {said} sector doing?")
    url = re.search(r"finlitventures\.com(/learn/sectors/[a-z0-9/-]{2,200})", line or "")
    if not url:
        return None
    from ..learn import pack
    for doc_id, view in pack.keys():
        d = pack.doc(doc_id, view) or {} if view == "quick" else {}
        if str(d.get("path") or "") != url.group(1):
            continue
        cos = next((x for x in d.get("sections") or [] if x.get("key") == "cos" and str(x.get("lead") or "").strip()), None)
        if cos is None:
            return None
        lead = " ".join(re.sub(r"<[^>]+>", "", str(cos["lead"])).split())
        try:
            day = _dt.date.fromisoformat(str(d.get("as_of") or "")[:10])
            when = f" · {day.day} {day:%b %Y}"
        except ValueError:
            when = ""
        return f"- {lead} (FinLit Learn: {d.get('title')} › {cos.get('title') or 'Companies'}{when}, finlitventures.com{url.group(1)}#cos)"
    return None


def _learn_page_of(line: str) -> str:
    """The Learn page a line cites ("Union Budget"), or "". Pure."""
    m = re.search(r"\(FinLit Learn: ([^›()]{2,80}?) (?:›|·)", str(line or ""))
    return m.group(1).strip() if m else ""


_DOWN_WORDS = {"fall", "fell", "falling", "fallen", "drop", "dropped", "dropping", "weaken", "weakened", "weakening", "decline", "declined",
               "slide", "slid", "slip", "slipped"}
_WHY_MOVED = re.compile(r"^\s{0,3}why (?:did|does|do|is|has|have|was) (?:the |india(?:'s|\u2019s) )?([a-z][a-z ]{1,25}?) (fall|fell|falling|fallen|drop|"
                        r"dropped|dropping|weaken|weakened|weakening|decline|declined|slide|slid|slip|slipped|rise|rose|rising|risen|gain|"
                        r"gained|gaining|strengthen|strengthened|strengthening|jump|jumped)\b", re.I)
_FUND_KIND = re.compile(r"^\s{0,3}what (?:is|are) (?:an? )?([a-z][a-z -]{1,25}?) (funds?|schemes?)\s{0,2}\?$", re.I)


def said_with_subject(own: str, sent: str) -> str:
    """A row's answer that does not say its subject, with it (#2900 f, g): "How much gold does the RBI hold?" answered "Worth $95.93 bn on
    4 Dec 2026." is "The RBI's gold was worth $95.93 bn on 4 Dec 2026."; "When is the next Budget?" answered "Monday 1 Feb 2027." is "The
    next Budget is on Monday 1 Feb 2027." Any other answer: as it is. Pure: tested."""
    own, sent = " ".join(str(own or "").split()), str(sent or "").strip()
    m = re.match(r"^how much ([a-z][a-z ]{1,30}?) (?:does|do) ((?:the )?[A-Za-z][A-Za-z ]{1,40}?) (?:hold|have|own|keep)\?$", own, re.I)
    if m and re.match(r"^worth\b", sent, re.I):
        whose = m.group(2) + ("'" if m.group(2).endswith("s") else "'s")
        return f"{whose[:1].upper() + whose[1:]} {m.group(1)} was {sent[:1].lower() + sent[1:]}"
    m = re.match(r"^what (?:is|are) (the [a-z0-9][a-z0-9' -]{1,40}?) (now|so far this year)\?$", own, re.I)
    if m and re.match(r"^[\d₹$]", sent):            # "What is the repo rate now?" answered "6.00%, from 4 Dec 2026, ..." (#2900, 29 Dec)
        return f"{m.group(1)[:1].upper() + m.group(1)[1:]} {'is' if m.group(2).lower() == 'now' else 'was'} {sent}"
    m = re.match(r"^when (?:is|are) ((?:the |an? )?[a-z0-9][a-z0-9' -]{1,40}?)\?$", own, re.I)
    if m and re.match(r"^(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\s)?\d{1,2}\s[A-Z][a-z]{2,8}\s(?:19|20)\d{2}\b", sent):
        what = m.group(1)
        return f"{what[:1].upper() + what[1:]} {'are' if own.lower().startswith('when are') else 'is'} on {sent}"
    return sent


_POLICY_RATE = ((r"\brbi\b|\breserve bank\b|\bmpc\b|\bmonetary policy committee\b", "repo rate"),)   # a central bank and its policy rate


_HAPPENS_WHEN = re.compile(r"^\s{0,3}(?:what happens to|how do(?:es)? [a-z ]{0,20}?change for|what do(?:es)? [a-z]{1,12} do to) (?:my |the |a |an )?"
                           r"([a-z][a-z' -]{1,40}?) (?:when|if) (?:the |a |an )?([a-z][a-z' -]{1,40}?) "
                           r"(rise|rises|go up|goes up|increase|increases|climb|climbs|fall|falls|go down|goes down|drop|drops|decline|declines)\s{0,2}\?$", re.I)
_UP_SAID = {"rise", "rises", "go", "goes", "increase", "increases", "climb", "climbs", "up"}
_HAPPENS_SKIP = {"the", "a", "an", "my", "of", "in", "and", "us", "india", "indian", "prices", "price", "rate", "rates", "value"}
_RATE_IS_YIELD = {"interest rates", "interest rate", "rates", "rate"}   # beside a bond, its rate is its yield (the coordinator, 29 Dec 2026)


def happens_row(thing: str, cause: str, move: str) -> List[str]:
    """#2900 (the coordinator, 29 Dec 2026, point 1): "What happens to bonds when interest rates rise?" is the row "Why do bond prices fall
    when yields rise?": a row whose part before "when" names the thing asked and whose part after it names the cause moving the same way;
    beside a bond, interest rates are its yields. Word sets only: no pattern is built from the question's words. [] for none. Pure: tested."""
    from .asksubject import stem
    up = move.split()[0].lower() in _UP_SAID
    cause = cause.strip().lower()
    if re.search(r"\bbonds?\b", thing, re.I) and cause in _RATE_IS_YIELD:
        cause = "yields"
    want = {stem(w) for w in re.findall(r"[a-z]{3,}", thing.lower()) if w not in _HAPPENS_SKIP}
    why = {stem(w) for w in re.findall(r"[a-z]{3,}", cause) if w not in _HAPPENS_SKIP}
    if not want or not why:
        return []

    def fits(x: str) -> bool:
        low = " ".join(x.split()).lower().rstrip("?")
        if " when " not in low:
            return False
        before, after = low.split(" when ", 1)
        said = after.split()[-1] if after.split() else ""
        if (said in _UP_SAID or said == "up") != up or said not in _UP_SAID | {"fall", "falls", "drop", "drops", "decline", "declines", "down"}:
            return False
        return want <= {stem(w) for w in re.findall(r"[a-z]{3,}", before)} and why <= {stem(w) for w in re.findall(r"[a-z]{3,}", after)}
    rows = _faq_rows(fits)
    return _row_line(rows[0]) if rows else []


_LEVEL_ASKED = re.compile(r"^\s{0,3}what (?:is|are) (india(?:'s|\u2019s) |the (?:country(?:'s|\u2019s) |indian )?)?([a-z][a-z /&-]{2,40}?)"
                          r"( now| today| currently| at present| right now)?\s{0,2}\?$", re.I)


def level_row(question: str) -> List[str]:
    """#2900 (the coordinator, 29 Dec 2026, point 2): "What is India's fiscal deficit?" (a country or "now" in it) asks the level: the held
    row giving it, dated ("The fiscal deficit was ₹9.54 lakh Cr to October 2026, 56.3% of the full-year target."), leads, and the meaning
    follows it. A row asking "What is the X now?" first, then "so far this year" or "latest", a target last. [] for no country or time asked,
    or no such row. Word comparison only. Pure apart from the pack: tested."""
    m = _LEVEL_ASKED.match(" ".join(str(question or "").split()))
    if not m or not (re.match(r"(?i)india|the (?:country|indian)", m.group(1) or "") or m.group(3)):
        return []
    what = " ".join(m.group(2).lower().split())
    heads = (f"what is the {what} ", f"what is india's {what} ", f"what was the {what} ")

    def own(x: str) -> bool:
        low = " ".join(x.split()).lower()
        return low.startswith(heads) or low.rstrip("?") in (h.strip() for h in heads)
    rows = [f for f in _faq_rows(own) if re.match(r"^[\d₹$]", f[4].strip())]
    if not rows:
        return []
    rank = lambda f: (0 if " now?" in f[3].lower() else 1 if re.search(r"\b(?:so far|latest|this year)\b", f[3], re.I) else 3 if "target" in f[3].lower() else 2)  # noqa: E731
    f = min(rows, key=rank)
    sent = next(iter(sentences(f[4], "A-Z₹0-9$", ".!?")), "")
    return _row_line(f, said_with_subject(f[3], sent))      # the meaning follows it: the composer adds the Glossary's, with why it matters


_MOVED_ASKED = re.compile(r"^\s{0,3}how much (?:did|has|have) (?:the )?(?:price of )?([a-z][a-z ]{1,25}?)(?: prices?)? (rise|risen|rose|gain|gained|go up|gone up|"
                          r"fall|fallen|fell|drop|dropped|lose|lost|go down|gone down|move|moved)\b ?([a-z0-9 ]{0,30}?)\s{0,2}\?$", re.I)


def moved_lines(lines: Sequence[str], question: str) -> Optional[Tuple[str, List[str]]]:
    """#2900 (the coordinator, 29 Dec 2026, point 2): "How much did gold rise this year?" asks a move: never "why gold rises". The lines
    that give a move of that thing with a figure stay; when none does, (the honest line, that thing's page under it). None for any other
    question or when a move is held. Pure apart from the pack: tested."""
    m = _MOVED_ASKED.match(" ".join(str(question or "").split()))
    if not m:
        return None
    what, when = m.group(1).strip(), m.group(3).strip()
    if not when or not re.search(r"\b(?:this|last|past|the) (?:year|month|week|quarter)\b|\b(?:in|since) (?:19|20)\d{2}\b", when, re.I):
        return None
    def moved(x: str) -> bool:
        body = x[2:_cite_at(x)]
        return x.startswith("- ") and not re.match(r"(?i)^why\b", faq_question_of(x) or "") and what.lower() in body.lower() and \
            bool(re.search(r"\b(?:rose|fell|gained|lost|up|down)\b[^.;]{0,40}?\d{1,3}(?:\.\d{1,2})?%", body))
    asked_year = bool(re.search(r"\byear\b|\b(?:19|20)\d{2}\b", when or "year", re.I))
    kept = [x for x in lines if moved(x) and (not asked_year or re.search(r"\b(?:year|12 months|20\d{2}[^.;]{0,30}\b20\d{2})\b", x[2:_cite_at(x)], re.I))]
    if kept:
        return None if kept == [x for x in lines if x.startswith("- ")] else ("", ["From FinLit Learn:", *kept])
    page = page_lead_line(f"How is {what} doing?")
    gap = f"FinLit doesn't hold {what.lower() if not what[:1].isupper() else what}'s price change {when}."
    return gap, (["From FinLit Learn:", page] if page else [])


# #2900 (the coordinator, 29 Dec 2026, 12:15 IST): one table of everyday equal words, used ONLY to find the held row whose own question holds
# the asked subject under another word ("Is the Nifty overvalued?": "Is the Nifty 50 expensive?"). It never rewrites what a reply says.
_EQUAL_WORDS = (("share", "shares", "stock", "stocks", "equity", "equities"), ("buy", "buying", "buyer", "buyers", "purchase", "purchasing"),
                ("sell", "selling", "seller", "sellers"), ("expensive", "overvalued", "overpriced", "costly", "pricey"),
                ("matter", "matters", "important", "importance"), ("move", "moves", "moving", "change", "changes", "changing"),
                ("allotment", "allotted", "allot"), ("hedge", "protect", "protection"),
                ("fall", "falls", "drop", "drops"), ("diversification", "diversified", "diversify"))
_EQUAL_PHRASES = (("are my shares safe", "what happens to my shares"), ("goes bankrupt", "shuts down"), ("go bankrupt", "shuts down"),
                  ("lose everything", "lose all money"), ("in the stock market", "in shares"), ("dividend is paid", "dividend"), ("do well", "gain"), ("in one", ""), ("interest rates", "rates"), ("interest rate", "rate"),
                  ("how much money do i need to start", "what is the minimum amount for"), ("start investing in shares", "buy first share"), ("start investing in stocks", "buy first share"), ("domestic institutional investors", "diis"), ("domestic institutions", "diis"),
                  ("fixed deposit", "fd"), ("ipo shares", "ipo"), ("get allotted", "allotment decided"),
                  ("best time", "better time"), ("against its own past", ""), ("market share", "marketshare"), ("share of", "portion of"), ("happens to the share price", "mean for holding"), ("happens to the price", "mean for holding"),
                  ("happens to my shares", "mean for holding"), ("so much", ""), ("every second", ""), ("every minute", ""), ("every day", ""))
_EQUAL_TOGETHER = ((("p/e", "high"), "expensive"),)      # "is its P/E high?" asks whether it is expensive
_ROW_STOP = frozenset("""a an the is are was were be been do does did done how what why when where which who whom whose can could would should
will shall may might must i me my mine we our you your it its this that these those there here of in on at to for from by with and or but as into
about than then so very more most really exactly just too also get got gets happen happens happened need needs want wants take takes long now
today some any against past net through""".split())
_ROW_COND = ("after", "when", "if", "during", "before", "following", "while", "once")      # a row narrowing to a case the question does not ask
_SAME_CASE = {"after": "when", "following": "when", "once": "when"}          # "when a dividend is paid" is "after a dividend"
_ROW_PAGE_BOUND = re.compile(r"\b(?:here|this|these|the (?:group|industry|sector|sub-industry|companies|company|stocks|shares|leaders))\b", re.I)


def _row_stem(w: str) -> str:
    for end, to in (("ies", "y"), ("ing", ""), ("ed", ""), ("s", "")):
        if len(w) > 4 and w.endswith(end) and not w.endswith("ss"):
            return w[: -len(end)] + to
    return w


_EQUAL_OF = {_row_stem(w): g[0] for g in _EQUAL_WORDS for w in g}


def _row_tokens(text: str, equal: bool) -> List[str]:
    t = re.sub(r"[?!.,;:()\"]", " ", str(text or "").lower().replace("\u2019", "'"))
    t = " " + " ".join(t.split()).replace("'s ", " ") + " "
    for said, same in (_EQUAL_PHRASES if equal else ()):
        t = t.replace(" " + said + " ", " " + same + " ")           # fixed words of the table: string work, no pattern from the question
    return re.findall(r"[a-z][a-z0-9/&+-]{0,30}", t)


def _row_words(text: str, equal: bool = True) -> set:
    """A question's subject words, light words and case words aside, each under its table word when `equal`. Pure."""
    out = {_row_stem(w) for w in _row_tokens(text, equal) if w not in _ROW_STOP and w not in _ROW_COND}
    if equal:
        out = {_EQUAL_OF.get(w, w) for w in out}
        for words, same in _EQUAL_TOGETHER:
            if set(words) <= out:
                out = (out - set(words)) | {same}
    return out


def _asked_row_words(question: str, equal: bool = True) -> set:
    got = _row_words(question, equal)
    if equal and _TIMING_ASKED.match(question or "") and "sell" in got and got & {"money", "bank", "account", "credit", "paid"}:
        return {"settlement", "money"}                       # "How long does selling a share take to reach the bank?": its settlement
    return got


def _row_fits(asked: set, own: set, page: set = frozenset(), parts: int = 1) -> int:
    """0: the row holds every asked word and adds no other; 1: it adds one word, or two when the row asks in two parts (`parts`: "What is
    T+1 settlement, and how does it affect when I get my money?"), none of them its own sector page's subject (`page`: "How have
    construction stocks moved?" is about construction); 2: the question holds every word of a row of three or more; -1: no fit. Pure."""
    if len(asked) < 2:
        return -1
    if asked <= own:
        extra = own - asked
        return 0 if not extra else (1 if len(extra) <= min(parts, 2) and not extra & page else -1)
    return 2 if len(own) >= 3 and own <= asked else -1


def _kind_narrowed(row: str, asked: set) -> bool:
    """Whether the row names a kind of share the question did not ask ("Why do small-cap shares fall more?" for "Why did the stock fall?"):
    a word not asked right before a share word. Pure."""
    toks = _row_tokens(row, True)
    for before, w in zip(toks, toks[1:]):
        if _EQUAL_OF.get(_row_stem(w)) == "share" and before not in _ROW_STOP and before not in _ROW_COND:
            if _EQUAL_OF.get(_row_stem(before), _row_stem(before)) not in asked:
                return True
    return False


def equal_row(question: str) -> List[str]:
    """The held row the question asks for under everyday equal words (_EQUAL_WORDS, _EQUAL_PHRASES): its first sentence, cited; [] for none.
    A row fits when its own question (before any colon) holds the asked words. It is taken only when the table bridges the wording (the same
    test without the table fails), or when a one-part question adds one word to the row's; a row that narrows to a case the question does not ask ("after a dividend")
    or speaks of its own page ("here", "these companies") is never taken. Pure apart from the pack: tested."""
    q = " ".join(str(question or "").split())
    asked, plain = _asked_row_words(q), _asked_row_words(q, equal=False)
    said = set(_row_tokens(q, False))
    cases = {_SAME_CASE.get(c, c) for c in _ROW_COND if c in said} | ({"when"} if _TIMING_ASKED.match(q) else set())
    if len(asked) < 2:
        return []
    names = {w.lower() for w in re.findall(r"(?<=[a-z,] )[A-Z][A-Za-z&]{1,20}", q)}    # a company or country the question names
    figures = set(re.findall(r"\d+(?:\.\d+)?", q.replace(",", "")))
    two_asked = bool(re.search(r", (?:and|or) |\? ", q))                # "..., and where should I keep it?": a part the row may not answer
    best, two = None, False
    for f, row, own, raw, page, row_cases, bound, parts in _equal_rows():
        if bound or row_cases - cases or not (asked & own) or (page and not page & asked):
            continue                                       # a sector page's row only for a question about that sector
        fit = _row_fits(asked, own, page, parts)
        bridged = (_row_fits(plain, raw, page, parts) != 0 if fit == 0 else       # the table was needed: for the fit itself, or for the
                   not (plain <= raw if fit == 1 else raw <= plain))              # asked words themselves
        if fit > 0 and not figures <= set(re.findall(r"\d+(?:\.\d+)?", row.replace(",", ""))):
            continue                                       # a figure the question gives ("₹1 crore in 15 years") stands in the row
        one_more = fit == 2 and len(asked - own) <= 1 and not two_asked
        if fit < 0 or not (bridged or one_more) or (fit > 0 and _kind_narrowed(row, asked)):
            continue          # beyond an exact fit, only where the table bridged the wording, or a one-part question adds one word to the row
        if fit == 2 and any(_row_stem(n) not in own for n in names):
            continue                                       # a row that leaves out the company asked about is not its row
        key = (fit, len(own ^ asked))
        if best is None or key < best[0]:
            best, two = (key, f), parts > 1
    if not best:
        return []
    said = [x for x in sentences(best[1][4], "A-Z₹0-9", ".!?") if len(x) <= 400]
    held = max(said, key=lambda x: (len(_row_words(x) & (asked - _row_words(best[1][3]))), len(_row_words(x) & asked)), default="")
    first = said[0] if said else ""          # a row asking two things: the sentence that speaks of the part asked ("allotment"), else the first
    pick = held if two and held and not _row_words(first) & asked and _row_words(held) & asked else first
    return _row_line(best[1], pick or None)


_EQUAL_ROWS: Dict[str, Any] = {}


def _equal_rows():
    """Each pack row with its words read once: (row, its question before any colon, its words with and without the table, its sector
    page's words, the cases it narrows to, whether it speaks of its own page)."""
    faqs = _pack_faqs()
    if _EQUAL_ROWS.get("key") is not faqs:
        out = []
        for f in faqs:
            row = f[3].split(":")[0]
            out.append((f, row, _row_words(row), _row_words(row, equal=False),
                        _row_words(f[0].split(":")[0]) if "/sectors/" in str(f[1]) else set(),
                        {_SAME_CASE.get(c, c) for c in _ROW_COND if c in set(_row_tokens(row, False))}, bool(_ROW_PAGE_BOUND.search(row)),
                        1 + len(re.findall(r", (?:and|or) | or ", row))))
        _EQUAL_ROWS.clear()
        _EQUAL_ROWS.update({"key": faqs, "rows": out})
    return _EQUAL_ROWS["rows"]


def diff_row(question: str) -> List[str]:
    """The held row that asks the very difference asked, both sides under the equal words ("FD vs debt fund": "What is a fixed deposit, and
    how is it different from a debt fund?"); [] for none or for two sides that are one thing ("a stock and a share"). Pure apart from the pack."""
    sides = diff_sides(question)
    if not all(sides):
        return []
    one, two = (_row_words(sd) for sd in sides)
    if not one or not two or one & two:
        return []
    both = [f for f in _pack_faqs() if re.search(r"\bdiffer", f[3], re.I) and one | two <= _row_words(f[3])]
    both = both or [f for f in _pack_faqs() if re.match(r"(?i)what are\b[^?]{1,80}\band\b", f[3]) and one | two <= _row_words(f[3])]   # B6:
    return _row_line(both[0]) if both else []          # "What are the Nifty 50 and the Sensex?", the row on the two, side by side


def row_answer(question: str) -> List[str]:
    """#2900 (the coordinator, 28 Dec 2026, with #2903's and #2905's rows): wordings that miss their own Learn row reach it by one rule each.
    A figure judged ("Is a P/E of 50 too high?") reaches "Is a high P/E bad?"; a difference asked reaches each side's own "What is X ...?"
    row, side by side ("T+0 and T+1"); buying to get a dividend is the record date and the ex-date (row_sentence is the last resort). [] for none.
    Pure apart from the pack: tested."""
    from .answergeneral import asked_words_of
    from .asksubject import stem
    q = " ".join(str(question or "").split())
    for asked in dict.fromkeys((q, term_plain(q))):          # the row asking this very question ("What is the cash reserve ratio now?")
        rows = _faq_rows(lambda x, a=asked.lower(): " ".join(x.split()).lower() == a)
        if rows:
            sent = next(iter(sentences(rows[0][4], "A-Z₹0-9", ".!?")), "")
            return _row_line(rows[0], said_with_subject(rows[0][3], sent))
    m = _WHY_MOVED.match(q)
    if m:                                                     # "Why did the rupee fall?": a reason its own page gives for that move,
        what, down = m.group(1).strip().lower(), m.group(2).lower() in _DOWN_WORDS     # never the arithmetic of the move (#2900 d)
        def reason(x: str) -> bool:
            r = _WHY_MOVED.match(" ".join(x.split()))
            return bool(r) and r.group(1).strip().lower() == what and (r.group(2).lower() in _DOWN_WORDS) == down
        rows = _faq_rows(reason)
        if rows or not equal_row(q):
            return _row_line(rows[0]) if rows else []
        return ["From FinLit Learn:", *equal_row(q)[1:]]      # no reason row: the row under everyday equal words ("Why does the price drop
    got = level_row(q)                                        # when a dividend is paid?": "Why does a share price fall after a dividend?")
    if got:                                                   # a country or "now" asked: the held level leads, the meaning after it
        return ["From FinLit Learn:", *[x for x in got if x.startswith("- ")]]
    rate = next((r for rx, r in _POLICY_RATE if re.search(rx, q, re.I)), None)
    if rate and _POLICY_LAST.search(q) and not _POLICY_NEXT.search(q) and not _POLICY_NOT.search(q):
        rows = _faq_rows(lambda x, w=f"what is the {rate} now?": " ".join(x.split()).lower() == w)
        if rows:                                              # "What did the RBI decide in its last meeting?": its policy rate's own row,
            sent = next(iter(sentences(rows[0][4], "A-Z₹0-9", ".!?")), "")     # dated, the decision it holds (#2900, 29 Dec)
            return _row_line(rows[0], said_with_subject(rows[0][3], sent))
    m = _HAPPENS_WHEN.match(q)
    if m:                                                     # "What happens to bonds when interest rates rise?": the row on that thing
        got = happens_row(m.group(1), m.group(2), m.group(3))     # when that cause moves that way (#2900, 29 Dec)
        if got:
            return got
    m = _FUND_KIND.match(q)
    if m:                                                     # "What is a small-cap fund?": what small cap means, when no row names it
        from .general import meaning_of
        if not meaning_of(f"{m.group(1)} {m.group(2)}") and meaning_of(m.group(1)):
            got = _glossary_line(m.group(1))
            return ["From FinLit Learn:", *got] if got else []
    m = _FIGURE_JUDGED.match(q)
    if m:
        side = "low" if m.group(2).lower() in ("low", "cheap", "small") else "high"
        want = f"is a {side} {m.group(1).strip().lower()} bad?"
        rows = _faq_rows(lambda x: x.strip().lower() == want)
        return _row_line(rows[0]) if rows else []
    m = _SIDE_JUDGED.search(q)
    if m:                                      # "Is a low P/B ratio good?": the row "Is a low P/B bad?", else the P/B meaning
        side, what = ("low" if m.group(1).lower().startswith("low") else "high"), m.group(2).strip()
        rows = _faq_rows(lambda x, w=f"is a {side} {what.lower()} bad?": x.strip().lower() == w)
        got = _row_line(rows[0]) if rows else _glossary_line(what)
        return (got if got[:1] == ["From FinLit Learn:"] else ["From FinLit Learn:", *got]) if got else []
    sides = diff_sides(q)
    if all(sides):
        got = diff_row(q)
        if got:                                               # "FD vs debt fund": the row that asks that very difference (#2900, 12:15 IST)
            return got
        got, kinds = [], []
        for side in sides:
            exact = _faq_rows(lambda x, sd=side: _asks_what(x, sd) == "")
            near = _faq_rows(lambda x, sd=side: bool(_asks_what(x, sd)))
            kinds.append(_asks_what(near[0][3], side) if near else "")
            got.append((_row_line(exact[0]) if exact else [], _glossary_line(side), _row_line(near[0]) if near else []))
        same_kind = all(kinds) and len(set(kinds)) == 1                  # "T+0 settlement" and "T+1 settlement": one kind, both rows
        got = [(e or n) if same_kind else (e or g) for e, g, n in got]   # else the row asking exactly that thing, or its Glossary meaning
        if not all(got):
            return []
        if all(got):
            return ["From FinLit Learn:"] + [x for g in got for x in g if x.startswith("- ")]
        return []
    if _FOREIGN_FLOW.search(q) and re.search(r"\blast month\b", q, re.I):
        first = _dt.date.today().replace(day=1) - _dt.timedelta(days=1)     # the last day of last month
        month = f"{first.strftime('%B')} {first.year}".lower()
        rows = _faq_rows(lambda x: bool(re.search(r"\bforeign (?:portfolio |institutional )?investors\b", x, re.I)) and month in x.lower()
                         and bool(re.search(r"\b(?:buy|bought|sell|sold)\b", x, re.I)))
        return _row_line(rows[0]) if rows else []
    if _ENTITLED.search(q):
        rows = _faq_rows(lambda x: "record date" in x.lower() and "ex-date" in x.lower())
        return _row_line(rows[0]) if rows else []
    got = equal_row(q)                                        # the row under everyday equal words (#2900, 29 Dec, 12:15 IST)
    return ["From FinLit Learn:", *got] if got and got[0] != "From FinLit Learn:" else got


def row_sentence(question: str) -> List[str]:
    """When nothing else reaches a row: the row whose own question names the asked subject and one of whose sentences holds every asked
    word ("What happens when a fund manager changes?": "When a fund manager changes, ..."). [] for none. Pure apart from the pack: tested."""
    from .answergeneral import asked_words_of
    from .asksubject import stem
    q = " ".join(str(question or "").split())
    asked = {stem(w) for w in asked_words_of(q) if w not in _FILLER}
    if len(asked) < 2:
        return []
    names = [w for w in re.findall(r"(?<!^)\b(?:[A-Z][A-Za-z&]{1,20}|\d{1,4})\b", q) if w not in ("I", "What", "When", "How", "Is", "Are")]
    for f in _pack_faqs():
        own = {stem(w) for w in re.findall(r"[a-z][a-z/&-]{1,30}", f[3].lower())}
        if not asked & own:
            continue
        for sent in sentences(f[4], "A-Z₹0-9", ".!?"):
            toks = set(re.findall(r"[A-Za-z&]{2,21}|\d{1,4}", sent + " " + f[3]))
            if any(n not in toks for n in names):
                continue                          # a name the question gives ("Nifty 50") stands in the row (word sets, no pattern)
            have = {stem(w) for w in re.findall(r"[a-z][a-z/&-]{1,30}", sent.lower())}
            have |= {stem(k) for k, alike in _SAME_THING.items() if any(stem(a) in have for a in alike)}   # "unblocked" is the refund
            timing = bool(_TIMING_ASKED.match(q))      # "How long does an IPO refund take?": the row's own question may name the IPO
            if (asked <= have or (timing and asked <= have | own and asked & (have - own))) and len(sent) <= 400 and not _EXAMPLE_SAID.match(sent):
                return _row_line(f, sent)             # the row's own question may name the subject ("IPO"); the sentence says the rest
    return []


def names_other_company(row_line: str, question: str) -> bool:
    """Whether a Learn line is a sector page's FAQ whose own question names a company the question does not ("What P/E and dividend yield
    does Hindustan Zinc have?" for "Does a high dividend yield mean a good stock?"): a capitalised name in it, outside the page's own title,
    that the question never says. String work only. Pure."""
    own = faq_question_of(row_line) or ""
    page = re.match(r"\(?FinLit Learn: ([^›]{1,120})›", row_line[_cite_at(row_line):].strip(" (")) if own else None
    if not own or not page or "/sectors/" not in row_line:
        return False
    said = {w.lower() for w in re.findall(r"[A-Za-z&]{2,30}", question or "")} | {w.lower() for w in re.findall(r"[A-Za-z&]{2,30}", page.group(1))}
    names = re.findall(r"(?<=[a-z,] )[A-Z][a-z][A-Za-z&]{1,25}", own)        # "Hindustan", "Zinc": a capitalised word inside the question
    return any(n.lower() not in said and n.lower()[:3] not in _NOT_A_COMPANY_MONTH and n.lower() not in _NOT_A_COMPANY for n in names)


_NOT_A_COMPANY_MONTH = frozenset("jan feb mar apr may jun jul aug sep oct nov dec".split())
_NOT_A_COMPANY = frozenset("india indian indians finlit nifty sensex budget union government centre china chinese us american europe "
                           "european japan asia world gulf middle east africa monsoon diwali gst fy".split())


def pack_answer(question: str) -> List[str]:
    """_pack_answer, then, with the explained answers on, row_sentence as the last resort (#2900); with them on, never a sector page's FAQ
    on one company for a question that names none (names_other_company)."""
    got = _pack_answer(question)
    if not got and branch_rules():
        short = term_plain(question)
        got = (_pack_answer(short) if short != question else []) or row_sentence(period_plain(question))
    if got and branch_rules() and names_other_company(next((x for x in got if x.startswith("- ")), ""), question):
        return []
    if got and branch_rules() and _WHAT_THING_ASKED.match(question or "") and not row_answer(question):
        from .answergeneral import asked_words_of
        from .asksubject import stem
        own = faq_question_of(next((x for x in got if x.startswith("- ")), "")) or ""
        words = [p for w in re.findall(r"[a-z][a-z/&+-]{1,30}", own.lower()) for p in [w, *w.split("-")] if p]
        held = {stem(w) for w in words} | {w[:5] for w in words}
        def about(plain: str) -> bool:                # every asked word ("small-cap": both parts) in the row's own question
            asked = [p for w in asked_words_of(plain) if w not in _FILLER for p in (w.split("-") if "-" in w else [w]) if len(p) > 1]
            return bool(asked) and all(stem(w) in held or w[:5] in held for w in asked)
        if not any(about(v) for v in dict.fromkeys((period_plain(question), term_plain(period_plain(question))))):
            got = []                                  # what a thing is, answered only by a row that asks about that thing (#2900 d, e)
    return got


_WHAT_THING_ASKED = re.compile(r"^\s{0,3}what (?:is|are|does) (?!(?:an? |the )?(?:good|ideal|healthy|bad|right|safe|normal|high|low|fair|reasonable)\b)"
                               r"(?![^?]{0,60}\b(?:on|in|of|for|now|today|current|latest|with)\b)(?:an? |the )?[A-Za-z][A-Za-z/&() -]{1,40}?"
                               r"(?: mean)?\s{0,2}\?$", re.I)


_TERM_SHORT: Dict[str, Any] = {}
_NOW_WORD = re.compile(r"\b(?:current|latest|present)\s(?=[a-z])", re.I)


def _term_shorts() -> List[Tuple["re.Pattern[str]", str]]:
    """(the Glossary term's full name, its short form) for each term written "Full name (SHORT)": "cash reserve ratio" → "CRR". Read once."""
    if "rx" not in _TERM_SHORT:
        out = []
        try:
            from .pages import glossary_terms
            for t in glossary_terms():
                m = re.match(r"^([A-Za-z][A-Za-z' -]{3,60}?)\s\(([A-Z][A-Za-z0-9&]{1,8})\)$", str(t.get("term") or "").strip())
                if m and " " in m.group(1):
                    out.append((re.compile(r"\b" + re.escape(m.group(1).lower()) + r"\b", re.I), m.group(2)))
        except Exception:  # noqa: BLE001  an unreadable Glossary shortens nothing
            out = []
        _TERM_SHORT["rx"] = sorted(out, key=lambda x: -len(x[0].pattern))
    return _TERM_SHORT["rx"]


def term_plain(question: str) -> str:
    """The question with a Glossary term's full name in its short form and "current" or "latest" read as now (#2900: "What is the current
    cash reserve ratio?" is "What is the CRR now?"'s question). Only for finding the pack's row; the reply's words stay the member's. Pure."""
    q = str(question or "")
    for rx, short in _term_shorts():
        if rx.search(q) and not re.search(r"\b" + re.escape(short) + r"\b", q):
            q = rx.sub(short, q, count=1)
    return _NOW_WORD.sub("", q)


_EXAMPLE_SAID = re.compile(r"^(?:As an? (?:worked )?example|For example|For instance|As an illustration|Illustration|In (?:SEBI's|its|the RBI's) own example|"
                           r"Say |Suppose |Imagine )", re.I)


def first_part_meaning(question: str) -> Optional[Tuple[str, str, str, str, str]]:
    """For "What is X?" asked as the first part of a held row's own question, word for word ("What is averaging down, and what are its
    risks?"): that row with its answer's first sentence, the meaning; None for any other question. Pure apart from the pack: tested."""
    from .askedas import _parts
    q = " ".join(str(question or "").split()).rstrip("?").lower()
    if not re.match(r"what (?:is|are) ", q):
        return None
    for title, path, as_of, fq, a in _pack_faqs():
        parts = _parts(fq)
        if len(parts) > 1 and " ".join(parts[0].split()).rstrip("?").lower() == q:
            first = next(iter(sentences(a, "A-Z₹0-9", ".!?")), "")
            if first and len(first) <= 400 and not _EXAMPLE_SAID.match(first):
                return title, path, as_of, fq, first
    return None


def _pack_answer(question: str) -> List[str]:
    """The coordinator (28 Dec 2026, #2873 review, point 2, rule ii): before "not held" is said of an asked term, the Learn pack's own FAQ
    answers are read. The sentence that, with its FAQ's own question, holds the asked head (or the Glossary's spelling of it, "STT":
    "securities transaction tax"), every word of the question's subject and the question's own words (answergeneral.asked_words_in), with a
    figure or a date, leads as one Learn line with its cite: the one that holds the most of the question's words; [] when none does. Pure
    apart from the pack and the Glossary: tested against the real pack."""
    from .answergeneral import asked_words_held, asked_words_in, asked_words_of
    from .asksubject import head_noun, holds_head, speaks_of, subject
    question = period_plain(question)
    if branch_rules():                                      # #2900: a wording that misses its own row reaches it (row_answer)
        got = row_answer(question)
        if got:
            return got
        got = _pack_line(first_part_meaning(question))      # "What is averaging down?": the first part of a row, word for word, is
        if got:                                             # answered by the row's meaning, never a later figure (the coordinator,
            return got                                      # 30 Dec 2026: a meaning asked is never led by a figure)
    if _REPORTED.search(question or ""):                    # "What did the RBI say about growth?": what the RBI expects for growth
        question = _REPORTED.sub(" ", re.sub(r"\b(?:has|have|had|did|does|do|is|are|was)\b", " ", question, count=1, flags=re.I))
    judged_asked = bool(_JUDGED.search(question or ""))
    if judged_asked:                                        # "a good/ideal/healthy ratio": the judgement is the FAQ's to give (#2900)
        question = " ".join(_JUDGED.sub(" ", question).split())
    head = head_noun(question)
    question = re.sub(r"(?<=[a-z])-to-(?=[a-z])", " to ", question)      # "debt-to-equity": its words, as the FAQ's sentences are read
    subj = subject(question)
    if not subj:
        return []
    if not head:                                           # no head noun: an FAQ whose own question holds every asked word (#2873, B)
        asked = asked_words_of(question)
        names = set(re.findall(r"\b[A-Z]{2,6}\b", question))             # the RBI, SEBI: a body asked about is part of what is asked
        if not asked or len(asked) + len(names) < 2:
            return []
        hits = [f for f in _pack_faqs() if asked_words_held(question, f[3]) == len(asked)
                and names <= set(re.findall(r"\b[A-Z]{2,6}\b", f[3]))]
        return _pack_line(next(((t, p, a, q, sent) for t, p, a, q, x in hits for sent in sentences(x, "A-Z₹0-9", ".!?")[:1]
                                if _HELD_FIGURE.search(sent) and len(sent) <= 400), None))
    whole = type(subj)(subj.words, False, subj.also)
    spelled = _spelled_out().get(head.upper(), "") if head.isupper() else ""
    rule = measure_rule(question)
    best, score = None, (False, 0)
    n_asked = len(asked_words_of(question))
    what_is = bool(re.match(r"^\s{0,3}what(?:'s|\s(?:is|are))\b", question, re.I))
    for title, path, as_of, q, a in _pack_faqs():
        if what_is and _COUNT_ASK.match(q):
            continue                                   # "What is X?" is never answered by how many X (point E)
        judged = judged_asked and bool(re.search(r"\b(?:should|good|right|healthy|ideal|safe)\b", q, re.I))
        if judged_asked and not judged:
            continue                                   # a judgement asked is answered only by an FAQ that gives one (#2900)
        judged = judged and holds_head(q, head)        # "What is a good debt-to-equity ratio?" answered by its own FAQ
        for i, sent in enumerate(sentences(a, "A-Z₹0-9", ".!?")):
            if _EXAMPLE_SAID.match(sent):
                continue                               # a worked example's figures are assumed, never the answer (#2900 a)
            if len(sent) > 400 or not (_HELD_FIGURE.search(sent) or (judged and i == 0)) or (rule is not None and not measure_said(rule, sent)):
                continue                               # the asked verb or measure is in the sentence itself (point 3)
            said = re.sub(r"(?<=[a-z])-to-(?=[a-z])", " to ", sent + " " + q)      # "debt-to-equity" holds debt and equity
            named = holds_head(q, head) or bool(spelled and spelled in sent.lower())   # the FAQ is about it, or the sentence spells it out
            if not named or not (speaks_of(said, whole) or (spelled and spelled in said.lower())):
                continue
            plain = said.replace(spelled, head) if spelled else said
            if not asked_words_in(question, plain if not spelled else plain + " " + head):
                continue
            got = asked_words_held(question, plain)
            if got < len(asked_words_of(question)) - len(asked_words_of(question)) // 4:
                continue                               # the pack is read without the search's ranking: every asked word but one in four
            # the FAQ whose own question holds every asked word leads; one that only names them in its answer comes after (#2905's STT rows)
            rank = (asked_words_held(question, q) >= n_asked, got)
            if rank > score:
                best, score = (title, path, as_of, q, sent), rank
    return _pack_line(best)


_JUDGED = re.compile(r"\b(?:good|healthy|ideal|right|safe|normal|reasonable|acceptable)\b", re.I)    # a judgement asked: the FAQ's view is its answer
_REPORTED = re.compile(r"\b(?:say|says|said|saying|tell|tells|told|think|thinks|thought)\b(?:\s(?:about|on|of))?", re.I)


# The coordinator's #2900 list (28 Dec 2026, b, d, e, f, g): a wording a Learn FAQ answers, listed as its equal. Each is (the member's
# wording, the FAQ's own question, word for word): the FAQ leads, with its cite; the lines found stay after it.
ASKED_AS: Tuple[Tuple["re.Pattern[str]", str], ...] = (
    (re.compile(r"^\s{0,3}how (?:fast|quickly) is (?:india(?:'s|\u2019s)? (?:economy|gdp)|the indian economy|india) growing\b|"
                r"^\s{0,3}(?:what is|how much is) india(?:'s|\u2019s)? (?:economic|gdp) growth(?: rate)?(?: now| today)?\s{0,3}\??$", re.I),
     "How fast is India's economy growing?"),            # #2905 put the row in the question's own words (B72)
    (re.compile(r"^\s{0,3}how (?:do i|do you|to|can i|is) (?:calculate|work out|compute|find)(?: the)? cagr\b|"
                r"^\s{0,3}what is the (?:formula|calculation) (?:of|for) cagr\b", re.I),
     "What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?"),
    (re.compile(r"^\s{0,3}(?:what is|how much is) the (?:total )?(?:aum|assets under management|size) of (?:indian |india(?:'s|\u2019s) )?"
                r"(?:the )?mutual funds?(?: industry)?(?: in india)?\s{0,3}\??$", re.I),
     "How big is the mutual fund industry?"),
    (re.compile(r"^\s{0,3}(?:what is|where is|how much is) the rupee(?: at)?(?: against| to| versus| vs\.?) the (?:us )?dollar(?: now| today)?\s{0,3}\??$|"
                r"^\s{0,3}what is the (?:rupee[- ]dollar|dollar[- ]rupee|usd[- /]inr) (?:rate|exchange rate)(?: now| today)?\s{0,3}\??$", re.I),
     "What is the rupee rate?"),
    (re.compile(r"^\s{0,3}how (?:do|can) (?:i|you|we) (?:know|tell|judge|find out|check)(?: if| whether)? an? (?:share|stock) is (?:overvalued|"
                r"expensive|overpriced)\s{0,3}\??$", re.I),
     "Is a high P/E bad?"),                          # #2900 (a): B100's own row
    (re.compile(r"^\s{0,3}what are india(?:'s|\u2019s) (?:biggest|largest|top|main) exports\s{0,3}\??$", re.I),
     "Which are India's top 10 export products and destinations?"),
)


def listed_equal(question: str, faq_question: str) -> bool:
    """Whether the question is listed in ASKED_AS as this FAQ question's equal (case and spacing aside). Pure: tested."""
    q = " ".join(str(question or "").split())
    held = " ".join(str(faq_question or "").split()).lower()
    return any(rx.search(q) and faq.lower() == held for rx, faq in ASKED_AS)


_NOTE_ONLY = re.compile(r"^(?:weights|data|figures|prices|values?|holdings) (?:at|as at|as of|on) [^.]{4,40}\.(?: (?:sources?|note):[^()]{0,300})?$|"
                        r"^(?:sources?|note):", re.I)
# a page's working note on its own figures (the coordinator, 30 Dec 2026, point 3): a bold label ("Statements.", "Official sources.") or a
# sentence on how FinLit treats what it shows ("as reported by each company ...; FinLit reports them and makes no forecast"); never a lead
_WORKING_LABEL = re.compile(r"^(?:statements|official sources|sources and dates|unlisted companies|methodology|how finlit (?:counts|reads) [a-z ]{1,30})\.\s", re.I)
_WORKING_SAID = re.compile(r"\bFinLit reports (?:them|it|these|this)\b|\bmakes no forecast\b|\bas reported by each company\b|"
                           r"\b(?:is|are) not in FinLit's data\b", re.I)


_AMOUNT_SAID = re.compile(r"₹|\d\s?%|\d\s?(?:cr|crore|lakh|billion|million|bps)\b", re.I)


def working_note(text: str) -> bool:
    """Whether a line is a page's working note: a working label first, or every sentence on how FinLit treats its figures. Pure: tested."""
    t = " ".join(str(text or "").split())
    if _WORKING_LABEL.match(t):
        return True
    parts = [p for p in re.split(r"(?<=[.!?]) (?=[A-Z])", t) if p.strip()]   # t's words are joined by one space
    return bool(parts) and all(_WORKING_SAID.search(p) and not _AMOUNT_SAID.search(p) for p in parts)   # a figure held: no note


# directions that must agree between what is asked and the line that leads (the coordinator, 30 Dec 2026, point 4): "Why does a weak rupee
# hurt some companies?" is never led by "A weak rupee usually helps IT"
_DIRECTIONS = (
    (re.compile(r"\b(?:hurts?|hurting|harms?|harming|hits?|damages?|bad for|worse)\b", re.I),
     re.compile(r"\b(?:helps?|helping|helped|benefits?|benefiting|boosts?|good for|better)\b", re.I)),
    (re.compile(r"\b(?:gains?|gaining|gained|profits? from)\b", re.I), re.compile(r"\b(?:lose|loses|losing|lost|losses)\b", re.I)),
    (re.compile(r"\b(?:rise|rises|rising|rose|go up|goes up|went up|climbs?)\b", re.I),
     re.compile(r"\b(?:fall|falls|falling|fell|go down|goes down|went down|drops?|dropping|dropped)\b", re.I)),
    # the coordinator (30 Dec 2026, 40 questions, point 1): above/below, high/low, buy/sell, up/down too; a "vs" or neutral wording says both
    (re.compile(r"\babove\b", re.I), re.compile(r"\bbelow\b", re.I)),
    (re.compile(r"\b(?:high|higher|highest)\b", re.I), re.compile(r"\b(?:low|lower|lowest)\b", re.I)),
    (re.compile(r"\b(?:buy|buys|buying|bought)\b", re.I), re.compile(r"\b(?:sell|sells|selling|sold)\b", re.I)),
    (re.compile(r"\bup\b", re.I), re.compile(r"\bdown\b", re.I)),
)


def _asked_direction(question: str, text: str, pairs: Sequence[Tuple[Any, Any]] = ()) -> Optional[bool]:
    """None when the question asks no direction of a pair or the text says it; False when the text says only the opposite one. `pairs`: only
    these (the buy/sell side alone, askedas's meaning rows); all of _DIRECTIONS by default."""
    q, t = str(question or ""), str(text or "")
    for a, b in pairs or _DIRECTIONS:
        for asked, other in ((a, b), (b, a)):
            if asked.search(q) and not other.search(q):
                if asked.search(t):
                    return None
                if other.search(t):
                    return False
    return None


def side_opposite(question: str, text: str) -> bool:
    """Whether the text is only of the other side of a trade than the one asked ("selling" a call, the "buyer"'s row; the coordinator, 30 Dec
    2026, 12:09 IST, point 5): the buy/sell pair alone, so an agreeing "lose" never hides it. Pure: tested."""
    return _asked_direction(question, text, (_SIDES,)) is False


_SIDES = (re.compile(r"\b(?:buy|buys|buying|bought|buyers?)\b", re.I), re.compile(r"\b(?:sell|sells|selling|sold|sellers?|writers?|writing)\b", re.I))


def direction_agrees(lines: Sequence[str], question: str) -> List[str]:
    """The lines with a lead that says the asked direction or none of its pair: a lead saying only the opposite goes, and so does every line
    saying only the opposite; nothing left, nothing (the honest reply follows). With the explained answers on (branch_rules). Pure: tested."""
    facts = [x for x in lines if x.startswith("- ")]
    if not facts or not branch_rules():
        return list(lines)
    def said(x: str) -> str:
        text = re.sub(r"^- \*\*[^*]{1,300}\*\*\s", "- ", x)[2:_cite_at(x)]
        row = faq_question_of(x)
        if row:                                   # a Learn row: its question and its answer's first sentence, as every path judges a row
            return row + " " + re.split(r"(?<=[.!?]) ", text + " ", maxsplit=1)[0]   # ("... priced below ..." later is no "below")
        return text
    if _asked_direction(question, said(facts[0])) is not False:
        return list(lines)
    kept = [x for x in facts if _asked_direction(question, said(x)) is None and _DIRECTION_SAID(question, said(x))]
    head = [x for x in lines if not x.startswith("- ")][:1] or ["From FinLit Learn:"]
    return head + kept if kept else []


def _DIRECTION_SAID(question: str, text: str) -> bool:
    """Whether the text says the direction the question asks (one of its pair's words)."""
    for a, b in _DIRECTIONS:
        for asked, other in ((a, b), (b, a)):
            if asked.search(question or "") and not other.search(question or "") and asked.search(text or ""):
                return True
    return False


_INDEX_PAGE = re.compile(r"\(FinLit Learn: ((?:Nifty|BSE|S&P BSE|India VIX)[A-Za-z0-9 &-]{0,40}?) ›")


def no_note_lead(lines: Sequence[str], question: str) -> List[str]:
    """#2900 h: a line that is only a note on other figures ("Weights at 30 Nov 2026. Source: Nifty 50 factsheet ...") never stands as line
    one: it follows a line that holds something, or goes; and a line from another index's page than the one the question names (Nifty
    Next 50 for "Nifty 50") goes. Pure: tested."""
    named = next((name for rx, _code, name in INDEX_NAMES if re.search(rx, question or "", re.I)), None)
    facts = []
    for x in lines:
        if not x.startswith("- "):
            continue
        page = _INDEX_PAGE.search(x[_cite_at(x):])
        if named and page and page.group(1).strip().lower() != named.lower():
            continue                                                        # another index's page
        facts.append(x)
    notes = [x for x in facts if _NOTE_ONLY.match(x[2:_cite_at(x)].strip()) or (branch_rules() and working_note(x[2:_cite_at(x)]))]
    held = [x for x in facts if x not in notes]
    if facts == [x for x in lines if x.startswith("- ")] and (not notes or (held and facts[0] in held)):
        return list(lines)
    head = [x for x in lines if not x.startswith("- ")][:1] or ["From FinLit Learn:"]
    return head + held + (notes if held else []) if held else []


_HOW_CALC = re.compile(r"^\s{0,3}how (?:do i|do you|to|can i|should i) (?:calculate|work out|compute|find)(?: the| a| an| my)? "
                       r"([A-Za-z][\w/&-]{1,20}(?: [A-Za-z][\w/&-]{1,20}){0,3})\s{0,3}\?$|"
                       r"^\s{0,3}how (?:is|are) (?:the |an? )?([A-Za-z][\w/&-]{1,20}(?: [A-Za-z][\w/&-]{1,20}){0,3}) (?:calculated|worked out|computed)\s{0,3}\?$",
                       re.I)


def formula_leads(lines: Sequence[str], question: str) -> List[str]:
    """#2900 d: "How do I calculate CAGR?" leads with the Glossary's own formula for the term, then the lines found (the worked FAQ). A term
    the Glossary gives no formula for, or any other question: the lines as they are. Pure over the Glossary file: tested."""
    m = _HOW_CALC.match(" ".join(str(question or "").split()))
    t = _glossary_of(next(g for g in m.groups() if g)) if m else None
    if not t or not str(t.get("formula") or "").strip():
        return list(lines)
    formula = str(t["formula"]).strip().rstrip(".")
    meaning = str(t.get("meaning") or "").strip()
    line = (f"- {t['term']}: {formula}. {meaning} (FinLit Glossary: {t['term']}, finlitventures.com/glossary#{t.get('id')})")
    rest = [x for x in lines if x.startswith("- ") and "(FinLit Glossary: " + str(t["term"]) not in x]
    return ["From FinLit Learn:", line] + rest


def equal_faq_leads(lines: Sequence[str], question: str) -> List[str]:
    """#2900 (b, d, e, f, g): a question listed as a Learn FAQ's equal (ASKED_AS) leads with that FAQ's answer and cite; a line already
    holding that FAQ moves to the front instead; the other lines stay after it. Any other question: the lines as they are. Pure apart from
    the pack: tested."""
    q = " ".join(str(question or "").split())
    want = next((faq for rx, faq in ASKED_AS if rx.search(q)), None)
    if not want:
        return list(lines)
    out = list(lines)
    mine = next((x for x in out if x.startswith("- ") and f"› {want}" in x), None)
    if mine is None:
        row = next((r for r in _pack_faqs() if r[3] == want), None)
        got = _pack_line(row)
        if not got:
            return out
        mine = got[1]
    else:
        out.remove(mine)
    rest = [x for x in out if x.startswith("- ")]
    return ["From FinLit Learn:", mine] + rest


def _pack_line(best: Optional[Tuple[str, str, str, str, str]]) -> List[str]:
    """One Learn FAQ sentence as a Learn line with its cite ("From FinLit Learn:" above it); [] for none."""
    if best is None:
        return []
    title, path, as_of, q, sent = best
    try:
        from datetime import date as _date
        when = f"{_date.fromisoformat(as_of[:10]).day} {_date.fromisoformat(as_of[:10]):%b %Y}"
    except ValueError:
        when = ""
    return ["From FinLit Learn:", f"- **{q}** {sent} (FinLit Learn: {title} › Questions people ask › {q}" + (f" · {when}" if when else "")
            + f", finlitventures.com{path}#faq)"]


_STATE_ASKED = re.compile(
    r"^how (?:is|are) (?:the |india(?:'s|\u2019s) |indian )?([a-z][a-z&-]{1,30}(?: [a-z][a-z&-]{1,30}){0,2}?)(?: sector| industry| market)? doing"
    r"(?: now| these days| this year| lately)?\s{0,2}\?$|"
    r"^how (?:has|have) (?:the |india(?:'s|\u2019s) |indian )?([a-z][a-z&-]{1,30}(?: [a-z][a-z&-]{1,30}){0,2}?)(?: sector| industry| prices?)? "
    r"(?:done|performed|fared|moved)(?: over| in| during)?(?: the)?(?: last| past| this)?(?: year| twelve months| 12 months| month| quarter)?\s{0,2}\?$|"
    r"^what (?:is|are) (?:the |india(?:'s|\u2019s) )?([a-z][a-z&-]{1,30}(?: [a-z][a-z&-]{1,30}){0,2}?) (?:now|today|right now)\s{0,2}\?$|"
    r"^what (?:is|are) india(?:'s|\u2019s) ([a-z][a-z&-]{1,30}(?: [a-z][a-z&-]{1,30}){0,2}?)\s{0,2}\?$", re.I)
_STATE_SKIP = {"the", "india", "indian", "sector", "industry", "market", "rate", "level", "size", "growth"}
_PAGE_ALIAS = {"auto": "automobile", "autos": "automobile", "reserve": "reserves", "forex": "forex",     # a short form members use
               "pharma": "pharmaceuticals", "banking": "banks", "telecom": "telecommunication", "realty": "realty"}


@functools.lru_cache(maxsize=1)
def _pack_pages() -> Tuple[Tuple[str, str, str, str, str, str], ...]:
    """(doc id, title, path, as of, the first free section's key, its lead sentence) of every Learn page in the pack, read once."""
    from ..learn import pack
    out = []
    try:
        for doc_id, view in pack.keys():
            if view != "quick":
                continue
            d = pack.doc(doc_id, view) or {}
            sec = next((x for x in d.get("sections") or [] if str(x.get("access") or "free") == "free"), None)
            if sec and str(sec.get("lead") or "").strip():
                out.append((str(doc_id), str(d.get("title") or ""), str(d.get("path") or ""), str(d.get("as_of") or ""),
                            str(sec.get("key") or ""), " ".join(str(sec["lead"]).split())))
    except Exception:  # noqa: BLE001
        log.warning("ask ladder: the Learn pack's pages could not be read", exc_info=True)
    return tuple(out)


_COUNT_WORD = re.compile(r"^(- (?:\*\*[^*]{1,200}\*\* |[^:()*]{1,80}: )?)\d{1,2} answers?: ")
_PASSED = re.compile(r" \(written before that date(?:, [^;()]{3,20})?; it has now passed\)")
_PASSED_ITEM = re.compile(r"(?:the |a |an )?[^():;]{3,80}? \(written before that date(?:, [^;()]{3,20})?; it has now passed\)(?: and |; |, |\.)?")
_NEXT_ASKED = re.compile(r"^\s{0,3}when (?:is|are|will) (?:the )?next\b|\bnext (?:meeting|policy|decision|review|date)\b.{0,40}\?$", re.I)


_HEADING_RUN = re.compile(r"(?<=[.;]) [A-Z][a-z]{2,15}\. (?=[A-Z0-9₹])")


def no_heading_run(line: str) -> str:
    """#2900 q: a page's tiles run together after its first sentence ("... on 4 Dec 2026. Size. FinLit tracks 41 listed banks ... Profit."):
    the line ends before the first one-word heading, its cite kept. A line with no such heading: as it is. Pure: tested."""
    cut = _cite_at(line)
    body, cite = line[:cut], line[cut:]
    m = _HEADING_RUN.search(body)
    if not m or m.start() < 40:
        return line
    return body[:m.start()].rstrip() + cite


def no_passed(line: str) -> str:
    """#2900 o: an item a Learn page marks as passed ("the minutes on 18 Dec 2026 (written before that date; it has now passed)") never
    reaches a member: in a list ("Next: A and B"), that item goes; a line of nothing else goes whole (""). Pure: tested."""
    if not _PASSED.search(line):
        return line
    cut = _cite_at(line)
    body, cite = line[:cut], line[cut:]
    body = _PASSED_ITEM.sub("", body)
    body = re.sub(r"(:) (?:and|;|,) ", r"\1 ", body)
    body = re.sub(r"^(- [^:]{1,40}):(?=[A-Za-z])", r"\1: ", body)
    if _PASSED.search(body) or not re.search(r"[A-Za-z0-9]", re.sub(r"^- (?:[^:]{1,40}:)?", "", body).strip(" .")):
        return ""
    return body + cite


def _not_a_sentence(x: str) -> bool:
    """A line of table cells ("Rupee · 11 Dec ₹92.70 a $ ...") or of a report's term list ("Net interest margin (NIM) Net interest income
    ..., 12 terms used in this report"): no sentence, so never line one (#2900 p, q)."""
    body = x[2:_cite_at(x)]
    return body.count(" · ") >= 2 or bool(_TERMS_HERE.search(x)) or bool(re.search(r"\b\d{1,3} terms used in this report\b", body))


_SOURCE_NOTE = re.compile(r"^(?:[A-Z][a-z]{1,20} ){1,3}(?:at|as of|on) \d{1,2} [A-Z][a-z]{2} 20\d\d\. Sources?: [^.]{3,200}\.?$")


def sentence_leads(lines: Sequence[str]) -> List[str]:
    """The first line that is a sentence leads, before any line of cells or of a term list (_not_a_sentence); words unchanged. A table's own
    source note ("Weights at 30 Nov 2026. Source: Nifty 50 factsheet ...", h1) answers nothing and goes. Pure: tested."""
    out = [x for x in lines if not (x.startswith("- ") and _SOURCE_NOTE.match(x[2:_cite_at(x)].strip()))]
    if not any(x.startswith("- ") for x in out):
        return [] if any(x.startswith("- ") for x in lines) else out
    facts = [i for i, x in enumerate(out) if x.startswith("- ")]
    if not facts or not _not_a_sentence(out[facts[0]]):
        return out
    hit = next((i for i in facts if not _not_a_sentence(out[i])), None)
    if hit is not None:
        out.insert(facts[0], out.pop(hit))
    return out


_MEASURE_ASKED = re.compile(r"^\s{0,3}what (?:is|are) (?:the |india(?:'s|\u2019s) )?(?:current |latest )?([a-z][a-z -]{1,40}?) (?:rate|ratio|level)"
                            r"(?: in india| of india| now| today)?\s{0,2}\?$", re.I)


def figure_needed(lines: Sequence[str], question: str) -> List[str]:
    """#2900 q: "What is the savings rate in India?" asks a figure; a line that holds no figure and never names what was asked (the
    difference between saving and investing, insurers' margins) answers something else and goes: the honest reply follows when none is
    left. Any other question: the lines as they are. Pure: tested."""
    q = " ".join(str(question or "").split())
    m = _MEASURE_ASKED.match(q)
    if not m or not re.search(r"\b(?:current|latest|now|today|india(?:'s|\u2019s)?)\b", q, re.I):
        return list(lines)            # "What is the cash reserve ratio?" asks the meaning
    words = [w[:5] for w in re.findall(r"[a-z]{3,}", m.group(1).lower())]
    asked = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in words) + r")", re.I) if words else None

    measure = re.search(r"\b(rate|ratio|level)\b", q[m.end(1):], re.I)
    phrase = re.compile(r"\b" + r"[a-z]{0,6} ".join(re.escape(w) for w in words) + r"[a-z]{0,6} " + re.escape(measure.group(1)) + r"\b",
                        re.I) if words and measure else None

    def answers(x: str) -> bool:                  # a figure, and what was asked: named in full in the line, or its page named for it
        cut = _cite_at(x)
        body, cite = x[2:cut], x[cut:]
        if re.match(r"(?:\*\*[^*]{1,200}\*\* )?(?:Example|For example|As a worked example|Illustration)\b", body):
            return False                          # a made-up example's figure answers no figure asked
        page = re.match(r" ?\(FinLit Learn: ([^›()]{2,120})", cite)
        return bool(re.search(r"\d", body)) and (bool(phrase and phrase.search(body))
                                                  or bool(page and asked and re.search(r"\b" + re.escape(words[0]), page.group(1), re.I)))
    facts = [x for x in lines if x.startswith("- ")]
    if not facts or answers(facts[0]):
        return list(lines)
    good = [x for x in facts if answers(x)]
    return (["From FinLit Learn:"] + good + [x for x in facts if x not in good]) if good else []


@functools.lru_cache(maxsize=1)
def _pack_sections() -> Tuple[Tuple[str, str, str, str, str, str], ...]:
    """(title, path, as of, section key, section title, lead) of every free section of every Learn page, read once."""
    from ..learn import pack
    out = []
    try:
        for doc_id, view in pack.keys():
            if view != "quick":
                continue
            d = pack.doc(doc_id, view) or {}
            for sec in d.get("sections") or []:
                if str(sec.get("access") or "free") == "free" and str(sec.get("lead") or "").strip():
                    out.append((str(d.get("title") or ""), str(d.get("path") or ""), str(d.get("as_of") or ""), str(sec.get("key") or ""),
                                str(sec.get("title") or ""), " ".join(str(sec["lead"]).split())))
    except Exception:  # noqa: BLE001
        log.warning("ask ladder: the Learn pack's sections could not be read", exc_info=True)
    return tuple(out)


_DATED_ITEM = re.compile(r"(?:the |a |an )?[^:;,]{2,60}? on (\d{1,2})(?:[–-]\d{1,2})? ([A-Z][a-z]{2}) (20\d\d)")


def next_page_line(question: str, today: Optional[Any] = None) -> Optional[str]:
    """#2900 o: "When is the next RBI policy?": the free section of the page asked about whose own first sentence names what comes next with a
    date ("Next: ... the next meeting on 3–5 Feb 2027"), an item dated before today taken out. None for any other question. Pure over the pack."""
    q = " ".join(str(question or "").split())
    m = re.match(r"^\s{0,3}when (?:is|are|will) (?:the )?next ([a-z][a-z' -]{1,60}?)(?: be| meeting| decision| announced| due)?\s{0,2}\?$", q, re.I)
    if not m:
        return None
    words = [w for w in re.findall(r"[a-z]{3,}", m.group(1).lower()) if w not in {"the", "meeting", "decision", "policy", "review"}] or \
        [w for w in re.findall(r"[a-z]{3,}", m.group(1).lower())]
    if today is None:
        from ..calendars import today_ist
        today = today_ist()
    for title, path, as_of, key, sec_title, lead in _pack_sections():
        low = title.lower()
        if not all(w in low for w in words) or not path.startswith("/learn/economy/"):
            continue
        if not re.search(r"\bnext\b", lead, re.I) or not _DATED_ITEM.search(lead):
            continue

        def gone(item: str) -> bool:
            d = _DATED_ITEM.search(item)
            try:
                return bool(d) and datetime.strptime(f"{d.group(1)} {d.group(2)} {d.group(3)}", "%d %b %Y").date() < today
            except ValueError:
                return False
        head = re.match(r"^((?:Next|Coming up|Due next)\s?:\s)", lead)
        pre = head.group(1) if head else ""
        first, _, after = lead[len(pre):].partition(", ")
        items = [x for x in re.split(r" and (?=(?:the |a |an )?[a-z])", first) if x]
        kept = [x for x in items if not gone(x)]
        if not kept:
            continue
        said = pre + " and ".join(kept) + (", " + after if after else "")
        try:
            from datetime import date as _date
            when = f" · {_date.fromisoformat(as_of[:10]).day} {_date.fromisoformat(as_of[:10]):%b %Y}"
        except ValueError:
            when = ""
        return f"- {said.rstrip()}" + ("" if said.rstrip().endswith((".", "!", "?")) else ".") + \
            f" (FinLit Learn: {title} › {sec_title}{when}, finlitventures.com{path}" + (f"#{key})" if key else ")")
    return None


_HOW_MANY = re.compile(r"^\s{0,3}how many ([a-z]{3,20}?)(?:ies|es|s)? (?:are|were|is|have|has|got)\b", re.I)


def count_needed(lines: Sequence[str], question: str) -> List[str]:
    """#2900 n: "How many companies are listed on the NSE?" asks a count of companies: a line that counts them ("2,370 companies") answers;
    a line on NSE's own listing does not, and goes; when none is left, [] (the honest reply follows). Any other question: as it is. Pure: tested."""
    m = _HOW_MANY.match(" ".join(str(question or "").split()))
    if not m:
        return list(lines)
    stem = m.group(1).lower()
    counted = re.compile(r"\d[\d,.]{0,12}(?: lakh| crore)? (?:[a-z-]{2,20} ){0,3}" + re.escape(stem) + r"[a-z]{0,4}\b", re.I)
    rest = [w[:5] for w in re.findall(r"[a-z]{4,}", m.string[m.end():].lower()) if w not in _STATE_SKIP and w not in {"there", "india"}]

    def counts(x: str) -> bool:                   # a count of the thing, with the question's own qualifier ("listed") beside it
        body = x[2:_cite_at(x)]
        def clause(c: "re.Match[str]") -> str:    # the count's own clause, never the one before it
            a = max(body.rfind(";", 0, c.start()), body.rfind(". ", 0, c.start()), c.start() - 30)
            b = min([i for i in (body.find(";", c.end()), body.find(". ", c.end())) if i >= 0] + [c.end() + 40])
            return body[max(0, a):b].lower()
        return any(not rest or any(w in clause(c) for w in rest) for c in counted.finditer(body))
    facts = [x for x in lines if x.startswith("- ")]
    good = [x for x in facts if counts(x)]
    if not facts or (good and facts[0] in good):
        return list(lines)
    return (["From FinLit Learn:"] + good + [x for x in facts if x not in good]) if good else []


_PEOPLE_ASKED = re.compile(r"^how many (?:people|persons|indians|individuals|investors|households)\b", re.I)
_PEOPLE_SAID = re.compile(r"\b(?:people|persons|indians|individuals|investors?|households|folios?)\b", re.I)


def people_needed(lines: Sequence[str], question: str) -> List[str]:
    """#2900 (B8): "How many people invest in mutual funds?" asks a count of people: a line with a figure on people, investors or their
    folios answers; a line on something else (the funds' overseas limits) never leads, and with none left, []. Any other question as it
    is. Pure: tested."""
    if not _PEOPLE_ASKED.match(" ".join(str(question or "").split())):
        return list(lines)
    def said(x: str) -> bool:
        body = x[2:_cite_at(x)]
        return bool(re.search(r"\d", body)) and bool(_PEOPLE_SAID.search(body))
    facts = [x for x in lines if x.startswith("- ")]
    good = [x for x in facts if said(x)]
    return (["From FinLit Learn:"] + good) if good else []


def next_date_leads(lines: Sequence[str], question: str) -> List[str]:
    """#2900 o: "When is the next RBI policy?" leads with the line that names the next date, never the last decision. Pure: tested."""
    out = [y for y in (no_passed(x) if x.startswith("- ") else x for x in lines) if y]
    if not _NEXT_ASKED.search(question or ""):
        return out
    own = next_page_line(question)
    if own:                                      # the page's own line on what comes next, dated
        return ["From FinLit Learn:", own] + [x for x in out if x.startswith("- ") and own[own.rfind(" (FinLit Learn: "):].split(" · ")[0] not in x]
    facts = [i for i, x in enumerate(out) if x.startswith("- ")]
    hit = next((i for i in facts if re.search(r"\bnext (?:meeting|policy|decision|review)\b[^.]{0,40}\b\d{1,2}(?:[–-]\d{1,2})? [A-Z][a-z]{2} 20\d\d",
                                              out[i][:_cite_at(out[i])])), None)
    if hit is not None and facts and hit != facts[0]:
        out.insert(facts[0], out.pop(hit))
    return out
# #2900 m: the whole market's flows asked, no sector named: the FPI page's own first sentence, dated; a sector's flows never stand for it
_TOPIC_PAGES = ((re.compile(r"^(?!.*\b(?:sector|industry|industries|companies|company|stocks? of|shares of|bank|banks|IT|pharma)\b)"
                            r"(?=.*\b(?:foreign (?:portfolio )?investors?|FPIs?|FIIs?|foreign institutional investors?)\b)"
                            r"(?=.*\b(?:sold|sell|selling|sales|bought|buy|buying|flows?|invest|invested|pulled|net)\b)", re.I), "B24"),)


def page_lead_line(question: str) -> Optional[str]:
    """#2900 l, p (the coordinator, 28 Dec 2026): "How is the auto sector doing?", "How has gold done over the last year?", "What is the PMI
    now?", "What is India's forex reserve?" ask after the very thing a Learn page is about: that page's own first sentence (its At a glance
    lead, dated) leads. The page is the one whose title holds every word asked (a word, or the start of one: "auto", Automobile); for "the X
    sector" the sector's own page; on a tie an economy page, then the shortest title. None for any other question or no such page."""
    q = " ".join(str(question or "").split())
    if branch_rules():                             # "the IT sector": information technology (case kept: "it" is never a sector)
        q = re.sub(r"\bIT\b", "information technology", q)
    topic = next((doc for rx, doc in _TOPIC_PAGES if rx.search(q)), None)
    m = _STATE_ASKED.match(q)
    if topic:
        return _page_line(next((p for p in _pack_pages() if p[0] == topic), None))
    if not m:
        return None
    asked = [w for w in re.findall(r"[a-z]{3,}", next(g for g in m.groups() if g).lower()) if w not in _STATE_SKIP]   # never "it"
    if not asked:
        return None
    sector = bool(re.search(r"\b(?:sector|industry)\b", q, re.I))

    def holds(title: str) -> bool:
        words = re.findall(r"[a-z]{2,}", title.lower())
        return all(any(t in (w, w + "s", _PAGE_ALIAS.get(w, w)) or (w.endswith("s") and t == w[:-1]) for t in words) for w in asked)

    def exact(title: str) -> bool:
        return " ".join(re.findall(r"[a-z]{2,}", title.lower())) in (" ".join(asked), " ".join(asked) + "s")
    pages = [p for p in _pack_pages() if holds(p[1]) and (p[2].startswith("/learn/economy/") or p[2].startswith("/learn/sectors/"))]
    if not pages:
        return None
    page = min(pages, key=lambda p: (
        not (sector and p[2].startswith("/learn/sectors/") and p[2].count("/") == 3), not exact(p[1]),
        (p[2].startswith("/learn/economy/") if sector and branch_rules() else not p[2].startswith("/learn/economy/")),   # a sector asked: its page
        p[2].count("/") if branch_rules() else 0, len(p[1].split())))      # the industry's own page before a part of it (#2900, 29 Dec)
    if branch_rules() and page[2].startswith("/learn/sectors/") and re.search(r"\bdoing\b", q, re.I):
        page = (*page[:5], growth_first(page[5]))   # "How is the auto sector doing?": its growth or profit first, its size after it
    return _page_line(page)


_GROWTH_SAID = re.compile(r"\b(?:revenue|sales|profits?|income|loans?|credit|deposits?|volumes?|registrations?|exports?)\b[^.;]{0,80}?"
                          r"\b(?:rose|fell|grew|growing|jumped|dropped|declined|up|down)\b|\b(?:rose|fell|grew)\b[^.;]{0,20}\d", re.I)


def growth_first(lead: str) -> str:
    """#2900 (the coordinator, 29 Dec 2026, point 1): a sector page's lead with its growth or profit sentence first and its size after it
    ("Revenue rose 29% in Jul-Sep 2026 and profit 19%, ... 210 listed companies, worth ₹35.96 lakh Cr; ..."). A lead with no such sentence,
    or one that already opens with it: as it is. Pure: tested."""
    told = [t for t in re.split(r"(?<=[.!?])\s(?=[A-Z0-9₹])", str(lead or "").strip()) if t]
    grew = [t for t in told if _GROWTH_SAID.search(t)]
    if not grew or not told or told[0] in grew:
        return str(lead or "")
    return " ".join(grew + [t for t in told if t not in grew])


def _page_line(page: Optional[Tuple[str, str, str, str, str, str]]) -> Optional[str]:
    """A page's own first sentence as a Learn line with its cite; None for no page."""
    if page is None:
        return None
    _id, title, path, as_of, key, lead = page
    if branch_rules():                             # a Glossary term's marks on the page ("constant currency" with its i button): the words alone
        lead = " ".join(re.sub(r"<[^>]{1,300}>", "", re.sub(r"<button\b[^>]{0,300}>[^<]{0,40}</button>", "", lead)).split())
    try:
        from datetime import date as _date
        when = f" · {_date.fromisoformat(as_of[:10]).day} {_date.fromisoformat(as_of[:10]):%b %Y}"
    except ValueError:
        when = ""
    return f"- {lead} (FinLit Learn: {title} › At a glance{when}, finlitventures.com{path}" + (f"#{key})" if key else ")")


def page_leads(lines: Sequence[str], question: str) -> List[str]:
    """The page's own first sentence (page_lead_line) leads, then the lines found, but for any from that same section. Pure over the pack."""
    line = page_lead_line(question)
    if not line:
        return list(lines)
    section = line[line.rfind(" (FinLit Learn: "):].split(" · ")[0].split(", finlitventures")[0]
    page = section.split(" › ")[0]
    first = next((x for x in lines if x.startswith("- ")), None)
    if first is not None and (faq_question_of(first) or first.startswith("- **") or " › Questions people ask" in first[_cite_at(first):]) \
            and page + " › " in first[_cite_at(first):]:
        return list(lines)                         # that page's own FAQ already leads: a question it was written for
    rest = [x for x in lines if x.startswith("- ") and section not in x]
    own = [line]
    if branch_rules() and line.startswith("- ") and re.search(r"\bdoing\b", question or "", re.I):
        at = _cite_at(line)                        # a sector's growth, then its size: each its own line, the same cite (#2900, 29 Dec)
        told = [t for t in re.split(r"(?<=[.!?])\s(?=[A-Z0-9₹])", line[2:at].strip()) if t]
        if len(told) > 1:
            own = [f"- {t}{line[at:]}" for t in told]
    return ["From FinLit Learn:", *own] + rest


def held_over(lines: Sequence[str], searched: Sequence[str], question: str) -> List[str]:
    """The coordinator (28 Dec 2026, #2873 point A): "What does a rate cut do to my home loan EMI?" was led by the compounding formula while
    the reply's own lines held the repo-cut row. When held_answer finds, among the lines read before the lead rules, a line that holds more
    of the question's own words than the line that now leads, held_answer's lines replace them; else []. Pure: tested."""
    from .answergeneral import asked_words_held
    if re.search(r",\s|;\s|\band\s(?:what|how|why|which|when|where|who|is|are|does|do|did)\b", question or "", re.I):
        return []                                  # a question of two parts keeps its clause answers (clause_answers)
    now = next((x for x in lines if x.startswith("- ")), None)
    if now is None or "FinLit Learn:" not in now[_cite_at(now):]:
        return []
    held = held_answer(searched, question) or pack_answer(question)       # the reply's own lines, else the pack's own FAQ (H1, #2900)
    facts = [x for x in held if x.startswith("- ")]
    if not facts:
        return []
    if now is None or now in facts or "FinLit Learn:" not in now[_cite_at(now):]:
        return []                                  # a live figure (a feed, a screen) is never replaced by a Learn row
    said = lambda x: x[2:_cite_at(x)] + " " + (faq_question_of(x) or "")          # noqa: E731
    return held if asked_words_held(question, said(facts[0])) > asked_words_held(question, said(now)) else []


_NOT_SUBJECT = frozenset("start starts starting started begin beginning rupee rupees dollar dollars crore crores lakh lakhs thousand "
                         "year years month months today now tell know explain money amount much many need needs get make use way best good "
                         "right current latest this fall fell falls rise rose rises moved move moves moving gain gained drop dropped way "
                         "one two three four five six seven eight nine ten they them their its we you me my has have had come came "
                         "down up important importance matter matters".split())          # a move, a count or a pronoun says how or who, never what


def _subject_nouns(question: str) -> Set[str]:
    """The asked subject's own words (asksubject.subject), less a shared verb, number or currency word ("start", "rupees")."""
    from .asksubject import subject
    subj = subject(question)
    from .answergeneral import asked_words_of
    stop = {w[:5] for w in _NOT_SUBJECT}
    words = set(subj.words if subj else ()) | {w.lower()[:5] for w in asked_words_of(question)}   # the subject read, and the asked words
    return {w for w in words if w.lower()[:5] not in stop and not re.match(r"^\d", w)}


def _holds_noun(text: str, nouns: Set[str]) -> bool:
    have = {w.lower().rstrip("s")[:5] for w in re.findall(r"[A-Za-z][A-Za-z-]{1,30}", text or "")}
    return any(n.lower().rstrip("s")[:5] in have for n in nouns)


_PUBLIC_NAMES = frozenset("Centre Center Government India Indian Indians States State Union Budget Parliament Reserve Bank Indian RBI SEBI "
                          "GST NSE BSE Nifty Sensex January February March April May June July August September October November "
                          "December Monday Tuesday Wednesday Thursday Friday IMF ECB Federal Fed World WTO OECD US UK China European "
                          "Europe Japan".split())     # a public body, a place or a date, never one company


def subject_gate(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """The coordinator (28 Dec 2026, #2873 point D): a Learn line leads only when its own FAQ question or its first sentence holds a noun of
    what was asked; a shared verb, number or currency word ("start", "5000 rupees") is no subject ("How do I start investing with 5000
    rupees?" is never led by the rupee's reference rates, "the IPO market this year" never by the SME listing rule). The first Learn line
    that holds one leads; when none does, the Learn lines go (the honest reply follows). Lines of no Learn block stand. Returns (lines,
    taken out). Pure: tested."""
    out = list(lines)
    nouns = _subject_nouns(question)
    rules = branch_rules()                                                  # #2900's two readings below: the explained answers on only
    try:
        named_doc = industry_doc(question) if rules else None
        industry = " ".join(re.findall(r"[a-z]+", str(named_doc).split("/")[-1].lower())) if named_doc else ""
    except Exception:  # noqa: BLE001
        industry = ""
    at = next((i for i, x in enumerate(out) if x.strip() == "From FinLit Learn:"), None)
    if not nouns or at is None:
        return out, []
    facts = [i for i in range(at + 1, len(out)) if out[i].startswith("- ")]
    if not facts:
        return out, []

    def opens(x: str) -> str:
        body = x[2:_cite_at(x)]
        cite = x[_cite_at(x):]
        own = re.search(r"›\s([^›()]{3,300}\?)\s·", cite)                   # "› Common questions › How much tax can ELSS save? ·"
        bold = re.match(r"^\*\*([^*]{3,300})\*\*", body)                     # "**Did foreign investors buy or sell in November 2026?**"
        title = re.match(r"\(FinLit Learn: ([^›()]{2,120}?) ›", cite.lstrip())    # the page the piece is on
        if rules and title and industry and " ".join(re.findall(r"[a-z]+", title.group(1).lower())) == industry:
            return question or ""                                           # the industry's own document the question names: read for it
        paged = None if rules else title                                    # the switch off: main's, the page's title its own subject too
        asks = " ".join(t for t in (faq_question_of(x), own and own.group(1), bold and bold.group(1), paged and paged.group(1)) if t)
        return asks + " " + (sentences(re.sub(r"^\*\*[^*]{1,300}\*\*\s*", "", body), "A-Z₹0-9", ".!?") or [""])[0]

    def another_name(x: str) -> bool:                                       # "Who owns La Opala, ...?" leads no general question (#2900)
        asks = faq_question_of(x) or ""
        if asks and " ".join(asks.lower().split()).rstrip("?") == " ".join((question or "").lower().split()).rstrip("?"):
            return False                                                    # the question's own FAQ: its answer names whom it must
        names = re.findall(r"(?<=\s)[A-Z][a-z]{2,}(?:\s[A-Z][a-z]{2,}){0,3}", " " + asks[asks.find(" ") + 1:] if " " in asks else "")
        body = re.sub(r"^\*\*[^*]{1,300}\*\*\s*", "", x[2:_cite_at(x)])
        names += re.findall(r"\b([A-Z][A-Za-z&]{1,30}(?:\s[A-Z][A-Za-z&]{1,30}){0,3})(?:'s|\u2019s)\s", body[:400])   # "MedPlus's promoter shares"
        names = [n[4:] if n.startswith("The ") else n for n in names]          # "The ECB's": the ECB
        if any(re.search(r"\b" + re.escape(w) + r"\b", body) for w in asked_names):
            return False                                                    # it speaks of the company the question names ("ITC's operating margin")
        return any(n and n not in (question or "") and n.split()[0] not in _PUBLIC_NAMES and n.split()[0].lower() not in _subject_nouns(question)
                   for n in names)

    asked_names = [w for w in re.findall(r"(?<=\s)[A-Z][A-Za-z&]{1,30}\b", " " + " ".join(str(question or "").split()[1:]))
                   if w not in _PUBLIC_NAMES and w != "FinLit"][:6]          # a company the question names: never "another name"

    def own_doc(x: str) -> bool:                                            # the industry's own page the question names ("the auto sector":
        title = re.match(r"\(FinLit Learn: ([^›()]{2,120}?) ›", x[_cite_at(x):].lstrip())   # Automobiles): its companies are its own (#2923)
        return bool(branch_rules() and title and industry and " ".join(re.findall(r"[a-z]+", title.group(1).lower())) == industry)

    holding = [i for i in facts if _holds_noun(opens(out[i]), nouns) and (not rules or own_doc(out[i]) or not another_name(out[i]))
               and not re.search(r"›\s(?:Company snapshots|Companies)\s›", out[i][_cite_at(out[i]):])]   # one company's line never leads a general ask
    if not holding:
        gone = [out[i] for i in facts]
        return [x for j, x in enumerate(out) if j not in facts and j != at], gone
    first = holding[0]
    if first != facts[0]:
        line = out.pop(first)
        out.insert(facts[0], line)
    return out, []


_COUNT_ASK = re.compile(r"^\s{0,3}how\smany\b", re.I)
_COUNT_SAID = re.compile(r"^(?:\*\*[^*]{1,300}\*\*\s*)?(?:about|around|nearly|over|some)?\s?[\d₹$][\d,.]*\s?(?:crore|lakh|million|billion|%)?\b", re.I)


def count_not_lead(lines: Sequence[str], question: str) -> List[str]:
    """The coordinator (28 Dec 2026, #2873 point E): "What is X?" never leads with a count of X ("What is a demat account and why do I need
    it?" is not led by how many demat accounts India has): a lead whose own FAQ asks "How many" or whose answer opens with a bare count goes
    after the first Learn line that does not. Pure: tested."""
    out = list(lines)
    if not re.match(r"^\s{0,3}(?:what|whats|what's)\s(?:is|are)\s(?:an?\s|the\s)?", question or "", re.I) or _COUNT_ASK.match(question or ""):
        return out
    facts = [i for i, x in enumerate(out) if x.startswith("- ")]
    if len(facts) < 2:
        return out

    def counts(x: str) -> bool:
        asks = faq_question_of(x) or ""
        return bool(_COUNT_ASK.match(asks)) or bool(_COUNT_SAID.match(x[2:]) and not asks)

    if not counts(out[facts[0]]):
        return out
    other = next((i for i in facts[1:] if not counts(out[i])), None)
    if other is None:
        return out
    line = out.pop(other)
    out.insert(facts[0], line)
    return out


_LEVEL_MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
_LEVEL_ABROAD = re.compile(r"\b(?:US|U\.S\.|American|euro|Euro|China|Chinese|Japan|Japanese|UK|British|German\w*|world|global|households?)\b")


class _Level:
    """A level read from an FAQ's own question and its answer's opening figure, read as level_now_leads reads a match."""
    def __init__(self, what: str, figure: str, month: str) -> None:
        self._g = (what, figure, month)

    def group(self, n: int) -> str:
        return self._g[n - 1]

    def start(self) -> int:
        return 0


_LEVEL_SAME = {"wholesale": "wpi", "wpi": "wpi", "retail": "cpi", "consumer": "cpi", "cpi": "cpi", "headline": "cpi"}
_LEVEL_PLAIN = frozenset("what is are was the a an india india's indian how much high now today current currently latest right present at "
                         "these days in of rate level price prices".split())


def level_qualifiers(text: str, head: str, found_text: bool = False) -> Set[str]:
    """The words that qualify a level's head in a question ("rural", "kerala", "wpi" for "wholesale"), the measure words read as one
    ("retail", "consumer", "CPI" are the CPI); in a found text, every word it carries (so its own qualifiers are there to match). Pure: tested."""
    low = str(text or "").lower()
    words = re.findall(r"[a-z]{2,20}", low)
    if found_text:
        return {_LEVEL_SAME.get(w, w) for w in words}
    at = low.find(head.lower())
    before = re.findall(r"[a-z]{2,20}", low[:at]) if at >= 0 else []
    after = re.findall(r"\b(?:in|of|for) ([a-z]{3,20})\b", low[at + len(head):]) if at >= 0 else []
    return {_LEVEL_SAME.get(w, w) for w in before[-2:] + after if w not in _LEVEL_PLAIN}


def level_now_leads(lines: Sequence[str], searched: Sequence[str], question: str) -> List[str]:
    """The coordinator (28 Dec 2026, #2873 point F): "What is the inflation rate in India right now?" leads with the newest held level of
    what was asked (CPI inflation of 6.17% in November 2026), wherever FinLit's lines or its Learn FAQ answers hold it, never with the row
    it sits in: "India's CPI inflation was 6.17% in November 2026." with that row's cite. Only a question asking now, of India, whose head
    is said "<head> of|was|at <figure> in <Month YYYY>"; any other question's lines stand. Pure apart from the pack: tested."""
    from .asksubject import head_noun
    out = list(lines)
    q = question or ""
    if not re.search(r"\b(?:now|right now|current(?:ly)?|latest|today|at present|these days)\b", q, re.I) or _LEVEL_ABROAD.search(q):
        return out
    head = head_noun(q)
    how = re.match(r"\s{0,3}how (?:much|high) is (?:india's |the )?([a-z]{4,20})(?: rate)? (?:now|today|right now)\b", q, re.I)
    head = head or (how.group(1) if how else "")              # "How much is India's inflation today?" (#2900 a)
    if not head or len(head) < 4:
        return out
    head = re.sub(r"^(?:wholesale|retail|consumer|rural|urban|core|food|headline)\s", "", head, flags=re.I)   # the measure is a qualifier
    rx = re.compile(r"\b((?:CPI\s|WPI\s|retail\s|wholesale\s|consumer price\s)?" + re.escape(head) + r")\s(?:of|was|at|stood at|is)\s"
                    r"(\d[\d.,]*%)\s(?:in|for)\s(" + _LEVEL_MONTHS + r"\s\d{4})", re.I)
    asked = level_qualifiers(q, head)

    def same_measure(m: Any, before: str) -> bool:
        """#2900 a: a qualifier the question gives (WPI, rural, Kerala) the found text must carry too, and a plain question is the CPI one,
        never a WPI row: any other measure or place is no lead."""
        said = level_qualifiers(m.group(1) + " " + before[-60:], head, found_text=True)
        return asked <= said and (asked or "wpi" not in level_qualifiers(m.group(1), head, found_text=True))
    found = []
    for x in list(searched) + list(lines):
        if not x.startswith("- "):
            continue
        body, cite = x[2:_cite_at(x)], x[_cite_at(x):]
        for m in rx.finditer(body):
            if not _LEVEL_ABROAD.search(body[max(0, m.start() - 60):m.start()]) and same_measure(m, body[:m.start()]):
                found.append((m, cite))
    if not found or asked:          # a qualified measure (WPI) is read from its own page too, not only from the lines found (#2900 a)
        own_q = re.compile(r"^\s{0,3}what is (?:india(?:'s|\u2019s) |the )?((?:CPI |WPI |retail |wholesale |consumer price )?" + re.escape(head)
                           + r") now\?$", re.I)
        own_a = re.compile(r"^(\d[\d.,]*%) (?:in|for) (" + _LEVEL_MONTHS + r" \d{4})\b")
        for title, path, as_of, fq, a in _pack_faqs():   # "What is WPI inflation now?" → "12.29% in October 2026."
            q_m, a_m = own_q.match(fq), own_a.match(a)
            if q_m and a_m and not _LEVEL_ABROAD.search(fq + " " + title):
                m = _Level(q_m.group(1), a_m.group(1), a_m.group(2))
                if same_measure(m, ""):
                    got = _pack_line((title, path, as_of, fq, a))
                    found.append((m, got[1][got[1].rfind(" (FinLit Learn:"):] if len(got) > 1 else ""))
        for title, path, as_of, fq, a in _pack_faqs():
            for m in rx.finditer(a):
                if not _LEVEL_ABROAD.search(a[max(0, m.start() - 60):m.start()] + " " + title) and same_measure(m, fq + " " + a[:m.start()]):
                    got = _pack_line((title, path, as_of, fq, a))
                    found.append((m, got[1][got[1].rfind(" (FinLit Learn:"):] if len(got) > 1 else ""))
    if not found:
        return out

    def when(m: Any) -> Tuple[int, int]:
        try:
            d = datetime.strptime(m.group(3)[:3] + " " + m.group(3)[-4:], "%b %Y")
            return d.year, d.month
        except ValueError:
            return 0, 0

    def page(cite: str) -> Tuple[bool, bool]:          # on a tie, the measure's own economy page before a sector's FAQ (#2900 a: WPI)
        low = cite.lower()
        return "/learn/economy/" in low, any(w in low for w in asked | {head.lower()})
    m, cite = max(found, key=lambda t: (when(t[0]), page(t[1])))
    what = m.group(1)
    at = cite.find(" › Questions people ask › ")
    if at >= 0:                  # the level is said in the reply's own words: the page is its source, never another FAQ's question (#2900 a)
        end = min([i for i in (cite.find(" · ", at), cite.find(", finlitventures", at)) if i >= 0] or [len(cite)])
        cite = cite[:at] + cite[end:]
    said = f"- India's {what[:1].lower() + what[1:] if not what[:3].isupper() else what} was {m.group(2)} in {m.group(3)}.{cite}"
    rest = [x for x in out if x.startswith("- ")]
    top = [x for x in out if not x.startswith("- ")][:1] or ["From FinLit Learn:"]
    return top + [said] + rest


def clause_answers(lines: Sequence[str], question: str) -> List[str]:
    """The coordinator (28 Dec 2026, #2873 review, point 2 b, rule iv): a question of two clauses ("What is the repo rate now and when is the
    next RBI meeting?") keeps an answer to each. A clause no line holds (answergeneral.held_score) takes the Learn pack's own FAQ answer to it
    (pack_answer), the first clause's before every line, a later one's after the first line. Pure apart from the pack: tested."""
    from .answergeneral import held_score
    from .asksubject import _FIRST_CLAUSE
    clauses = [c.strip(" ,") for c in _FIRST_CLAUSE.split(" ".join(str(question or "").split())) if c.strip(" ?.,")]
    if len(clauses) < 2:
        return list(lines)
    out = list(lines)
    for n, c in enumerate(clauses):
        c = c.rstrip("?") + "?"
        facts = [x for x in out if x.startswith("- ") and not x.rstrip().endswith(":") and not _NOT_HELD_LINE.match(x)]
        if any(held_score(c, x[2:_cite_at(x)], x[_cite_at(x):], True) for x in facts):
            continue                                   # a line speaks of this clause already, figure or not
        got = pack_answer(c)
        if not got:
            continue
        line = got[1]
        at = next((i for i, x in enumerate(out) if x in facts), len(out))
        if n and at < len(out):
            at += 1
        if not any(x.rstrip().endswith(":") and "FinLit Learn" in x for x in out[:at]):
            out[at:at] = ["From FinLit Learn:", line] if not out or at == len(out) else [line]
        else:
            out[at:at] = [line]
    return out


def faq_question_of(line: str) -> Optional[str]:
    """The question a Learn FAQ line answers, read off its cite ("… › Questions people ask › Who owns La Opala? · …"), or None for any other line.
    Pure: tested."""
    m = _FAQ_OF.search(str(line or "")) if str(line or "").startswith("- ") else None
    return " ".join(m.group(1).split()) if m else None


def _cite_at(line: str) -> int:
    """Where a line's own cite starts (its last "(FinLit"), or the line's length for none."""
    at = line.rfind(" (FinLit")
    return at if at >= 0 and line.rstrip().rstrip(".").endswith(")") else len(line)


def closest_on_subject(question: str, piece: Dict[str, Any], pair: Optional[Dict[str, str]]) -> Tuple[str, Optional[Dict[str, str]]]:
    """For a closest question (faqlead): the pair the line cites (its heading's own) when it speaks of the question's subject, else faqlead's
    own pick when that does, else any pair that does; ("off", None) when none speaks of it (MKT-23: the put-call ratio is never answered with
    what factor ETFs cost). The subject: asksubject.subject (the Glossary term, a name, or the rarest word). Pure: tested."""
    from .asksubject import speaks_of_question, subject
    from .faqlead import _pairs
    subj = subject(question)
    if not subj:                                         # no subject to share (NEW-04 "this week, in five points"): nothing is close
        return "off", None
    pairs = [{"q": str(x["q"]).strip(), "a": str(x["a"]).strip()} for x in _pairs(piece)]
    heading = str(piece.get("source") or "").rsplit(" › ", 1)[-1].strip()
    cited = next((x for x in pairs if x["q"] == heading), pairs[0] if pairs else None)
    defining = asks_what_it_is(question)                 # "What is inflation?": only a pair saying what it is, never a figure of it
    from .asksubject import a_part_for_the_whole, place_clash
    one = len(subj.words) == 1                           # a one-word subject (China, GDP): the pair's own question asks of it, never only its answer
    for cand in [cited, pair, *pairs]:                   # ("Who else makes electrodes?" names China in its answer, not what it asks)
        if cand and speaks_of_question(cand["q"] + " " + cand["a"], question, subj) and (not defining or _defines(cand["q"], subj)) \
                and _asks_of(cand["q"] + " " + heading_page(piece), subj) and (not one or _shares_more(question, cand["q"], subj)) \
                and not place_clash(question, cand["q"] + " " + cand["a"]) and not a_part_for_the_whole(question, cand["q"]):
            return "closest_question", cand
    return "off", None


def _asks_of(text: str, subj: Any) -> bool:
    """Whether a pair's own question (or its page's title) carries a word of the subject, not only its answer (CUR-07's reserves are not asked
    by "What did the government change for PVC?")."""
    from .asksubject import speaks_of
    return any(speaks_of(text, type(subj)((w,), True)) for w in subj.words) or speaks_of(text, subj)


def _shares_more(question: str, asked: str, subj: Any) -> bool:
    """Whether a pair's own question shares one content word of the question beyond its one-word subject (China's trade surplus is not "How
    fast is China growing?")."""
    from .asksubject import GENERAL, stem, words
    def own(t: str) -> set:
        ws = [w for w in words(t) if w.lower() not in GENERAL and len(w) > 2]
        return {stem(w) for w in ws} | {stem(w.rstrip("s")) for w in ws}
    return bool((own(question) - set(subj.words)) & own(asked))


def heading_page(piece: Dict[str, Any]) -> str:
    """The page a FAQ piece's source names ("FinLit Learn: Global growth and China › Questions people ask › ..." -> "Global growth and China")."""
    src = str(piece.get("source") or "")
    return re.sub(r"^\s{0,3}FinLit Learn:\s{0,3}", "", src.split(" › ", 1)[0]).strip()


_FIGURE_ASK = re.compile(r"\b(?:now|today|current|latest|this (?:year|month|week|quarter)|so far|target|last|share of|per cent|%|how much|"
                         r"how many|when|level|price|rate of)\b", re.I)


_NOT_A_TERM = re.compile(r"\b(?:rules?|difference|differences|impact|effect|effects|benefits?|risks?|steps|ways|options|types|kinds|reasons?|"
                         r"largest|biggest|top|best|main|key|latest|new)\b", re.I)


def asks_what_it_is(question: str) -> bool:
    """A question asking what a thing is ("What is inflation, and why does a little help?"), never one asking a figure of it ("What is the
    repo rate now?", "What is India's fiscal deficit target for this year?"). Pure: tested."""
    m = _DEFINE_ASK.match(question or "")
    if not m or _FIGURE_ASK.search(question or "") or _NOT_A_TERM.search(m.group(0)):
        return False
    from .asksubject import words
    return len([w for w in words(m.group(0)) if w.lower() not in ("what", "who", "is", "are", "a", "an", "the")]) <= 4


def _says_what(text: str, subj: Any) -> bool:
    """Whether a line says what the subject is: one of its words, then within three words "is", "are", "means" or "refers"."""
    from .asksubject import stem
    toks = re.findall(r"[A-Za-z][A-Za-z'-]*", text or "")
    for k, w in enumerate(toks):
        if stem(w) in subj.words or stem(w.rstrip("s")) in subj.words:
            if any(t.lower() in ("is", "are", "means", "refers") for t in toks[k + 1:k + 4]):
                return True
    return False


def _defines(asked: str, subj: Any) -> bool:
    """Whether a pair's question asks what the subject itself is ("What is inflation?"), never a figure of something more ("What is euro area
    inflation now?")."""
    from .asksubject import GENERAL, stem, words
    m = _DEFINE_ASK.match(asked or "")
    if not m:
        return False
    rest = [w for w in words(m.group(0)) if w.lower() not in ("what", "who", "is", "are", "a", "an", "the") and w.lower() not in GENERAL]
    return bool(rest) and all(stem(w) in subj.words or stem(w.rstrip("s")) in subj.words for w in rest)


_DEFINE_ASK = re.compile(r"\s{0,3}(?:what|who) (?:is|are) (?:an? |the )?[^,?]{2,60}?(?:\?|,| and (?:why|how|what|which|when))", re.I)


def on_subject_lines(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """After a FAQ went off the subject, the Learn lines that do not speak of the question's subject go too (the coordinator, 27 Dec 2026:
    no answer made of something else; MFD-17's exit load is never led by REITs' tenant exits). Returns (lines, taken out). Pure: tested."""
    from .asksubject import place_clash, speaks_of_question, subject
    subj = subject(question)
    if not subj:
        return list(lines), []
    defining = asks_what_it_is(question)                   # "What is inflation?": only a line saying what it is ("Inflation is ...")
    out: List[str] = []
    gone: List[str] = []
    for x in lines:
        learn = x.startswith("- ") and "(FinLit Learn:" in x and not x.rstrip().endswith(":") and faq_question_of(x) is None   # a FAQ was judged
        said = x[:_cite_at(x)]
        if learn and (not speaks_of_question(said, question, subj) or (defining and not _says_what(said, subj)) or place_clash(question, said)):
            gone.append(x)
        else:
            out.append(x)
    return out, gone


_SENTENCE_END = re.compile(r"(?<=[.!?])\s{1,4}(?=[A-Z₹$])")
_SENTENCE_FIGURE = re.compile(r"\d[\d,.]*\s?%|[₹$€£]\s?\d|\b\d[\d,.]*\s?(?:bn|billion|million|trillion|crore|cr|lakh|tonnes|points|times)\b", re.I)   # a year alone is no figure


def held_sentence(question: str, text: str) -> str:
    """The sentence of a FAQ answer that holds the asked head noun (asksubject.head_noun, two words or more, as one phrase) with a figure, within 45 words
    (WRITER, the coordinator's point 3, 28 Dec 2026: XIM-02 asked how India's services exports grew; an IT-exports FAQ, read as off the
    subject, answers "Services exports were $256.8 bn in Apr–Oct 2026, up 9.7%"); "" for none. Pure: tested."""
    from .asksubject import head_noun
    head = head_noun(question)
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9&]+", head)]
    if len(words) < 2:                                    # one word ("inflation", "debt", "highlights") is too weak to pick a sentence by
        return ""
    body = re.sub(r'^The closest question FinLit answers is: "[^"]{3,300}"\s*', "", " ".join(str(text or "").split()))   # the guard's frame
    body = re.sub(r"^\*\*[^*]{2,300}\*\*\s*", "", body)
    phrase = re.compile(r"\b" + r"(?:['’]s)?\s{1,3}".join(re.escape(w) for w in words) + r"\b", re.I)          # the head as one phrase
    parts = [c for sent in _SENTENCE_END.split(body) for c in (re.split(r";\s{1,3}(?:and\s{1,3})?", sent) if len(sent.split()) > 45 else [sent])]
    for sent in parts:
        sent = sent.strip().rstrip(";")
        sent = (sent[:1].upper() + sent[1:]) if sent[:1].islower() else sent
        sent = sent if sent.endswith((".", "!", "?")) or not sent else sent + "."
        low = sent.lower()
        if phrase.search(low) and _SENTENCE_FIGURE.search(sent) and len(sent.split()) <= 45 \
                and not sent.rstrip().endswith("?"):
            return sent.strip()
    return ""


def own_faq_leads(lines: Sequence[str], question: str) -> List[str]:
    """With the explained answers off (the coordinator's ruling, 28 Dec 2026): the Learn FAQ line whose own question is the one asked (word
    for word or its listed equal: faqlead's "straight") leads its block; nothing else moves, nothing is rewritten or dropped. Pure: tested."""
    from .faqlead import faq_lead
    out = list(lines)
    facts = [i for i, x in enumerate(out) if x.startswith("- ")]
    for i in facts:
        x = out[i]
        if faq_question_of(x) is None:
            continue
        cut = _cite_at(x)
        source = x[cut:].strip().lstrip("(").rstrip(".").rstrip(")").split(" · ")[0].split(", finlitventures")[0].strip()
        if faq_lead(question, {"kind": "faq", "text": x[2:cut].strip(), "source": source})[0] == "straight":
            if i != facts[0]:
                out.insert(facts[0], out.pop(i))
            break
    return out


def faq_lead_lines(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """The one FAQ-lead rule (faqlead.faq_lead, WRITER's, the coordinator's ruling of 27 Dec 2026) on every Learn FAQ line, since the composer may
    lead with any of them: "straight" keeps only the pair asked, under its question (no other question's pair: the coordinator's rule 4);
    "closest_question" opens the first FAQ line, when no fact line stands above it (the one that leads), with CLOSEST_QUESTION and that pair's answer, words
    unchanged, its cite kept, and gives a later one only that pair under its own question; "off" takes the line out
    (another line leads, or the honest reply follows). Returns (lines, taken out). Pure: tested."""
    from .faqlead import ANSWERED_AS, answer_line, faq_lead, unframed
    out: List[str] = []
    gone: List[str] = []
    seen = False
    facts_before = False
    kept_faq = False                                      # a FAQ line kept above (every one before taken out: the next still leads)
    for line in lines:
        kept_faq = kept_faq or bool(out and faq_question_of(out[-1]) is not None)
        if faq_question_of(line) is None:
            out.append(line)
            facts_before = facts_before or (line.startswith("- ") and not line.rstrip().endswith(":"))
            continue
        line = _framed_first(line)                        # a reached FAQ's answer-first line (piece_text) is judged as its pair, framed once
        cut = _cite_at(line)
        cite = line[cut:]
        source = cite.strip().lstrip("(").rstrip(".").rstrip(")").split(" · ")[0].split(", finlitventures")[0].strip()
        piece = {"kind": "faq", "text": line[2:cut].strip(), "source": source}
        how, pair = faq_lead(question, piece)
        if how == "closest_question":                     # the coordinator (27 Dec 2026): the pair the line cites, when it speaks of the subject;
            how, pair = closest_on_subject(question, piece, pair)   # never a closest question off the question's subject
        if how == "closest_question" and pair and asks_a_part(question, pair):
            how = "straight"                              # the FAQ asks a part of what was asked, in other words: shown straight, no frame
        if how == "off" and pair and answers_a_clause(question, pair):
            how = "straight"                              # #2873 review, point 2 b: "when is the next RBI meeting?" has its FAQ, shown straight
        first = not seen and not facts_before             # the line that leads: no fact line above it
        seen = True
        held = held_sentence(question, line[2:cut]) if how == "off" and not facts_before and not kept_faq else ""
        if held:                                          # point 3 (XIM-02): an off pair whose answer holds the asked subject with a figure
            out.append("- " + held + " " + ANSWERED_AS.format(ask=faq_question_of(line) or "") + cite)   # leads by that sentence, framed
        elif how == "off":
            gone.append(line)
        elif how == "closest_question" and pair and first and answer_line(unframed(pair["a"]), pair["q"]):
            said = answer_line(unframed(pair["a"]), pair["q"]).rstrip()          # the coordinator (27 Dec 2026): line one is the answer, with its
            out.append("- " + said + ("" if said.endswith((".", "?", "!")) else ".") + " "    # subject; which question FinLit answers comes after it
                       + ANSWERED_AS.format(ask=pair["q"]) + cite)
        elif how in ("straight", "closest_question") and pair:  # a later FAQ, or a leading one whose answer has no readable subject: its pair
            own = branch_rules() and " ".join(str(question or "").split()).lower() == " ".join(str(pair["q"]).split()).lower()
            rest = part_not_held(question, pair) if first and not own else None    # a row asked word for word answers all of itself
            said = unframed(pair["a"]).rstrip()
            if rest:                                      # the coordinator (27 Dec 2026): the next words say which part is not held
                said += ("" if said.endswith((".", "?", "!")) else ".") + f' FinLit does not hold the other part asked ("{rest[:1].upper() + rest[1:]}").'
            out.append("- **" + pair["q"] + "** " + said + cite)
        else:
            out.append(line)
    return out, gone


_ANSWERED_AT = re.compile(r'^(- )(.{1,1500}?) FinLit answers this as: "([^\n]{3,300}?\?)"( \(FinLit.{0,600})?$', re.M)


def _framed_first(text: str) -> str:
    """The text as the on-topic guard reads it: a closest line ("<answer> FinLit answers this as: "<question>"") with the FAQ's question first,
    as it was judged before the answer came first (the guard reads each line by its first sentence: XIM-06's Taiwan exports pair). Pure."""
    return _ANSWERED_AT.sub(lambda m: f'{m.group(1)}The closest question FinLit answers is: "{m.group(3)}" {m.group(2)}{m.group(4) or ""}', text or "")


def _meaning_once(gap: Optional[str], lines: Sequence[str]) -> List[str]:
    """The composed lines without a "What it means" part that only repeats the Glossary meaning the gap line already gives (the coordinator,
    27 Dec 2026, EDU-05: the definition once, not before the gap and again under it); the later parts are numbered again. Pure: tested."""
    m = re.match(r"^(.{2,80}?), as FinLit's Glossary defines it: ", gap or "")
    out = list(lines)
    if not m:
        return out
    from .explain import HEADINGS
    head = HEADINGS[0].split(". ", 1)[1]
    at = next((k for k, x in enumerate(out) if re.fullmatch(r"\d{1,2}\. " + re.escape(head), x.strip())), None)
    if at is None:
        return out
    end = next((k for k in range(at + 1, len(out)) if re.fullmatch(r"\d{1,2}\. .{2,60}", out[k].strip())), len(out))
    body = [x for x in out[at + 1:end] if x.strip()]
    if not body or not all(x.startswith(f"- {m.group(1)}:") for x in body):
        return out
    out = out[:at] + out[end:]
    while out and not out[-1].strip():
        out.pop()
    n = 0
    for k, x in enumerate(out):                                  # the parts left numbered from 1 again
        h = re.fullmatch(r"(\d{1,2})\. (.{2,60})", x.strip())
        if h:
            n += 1
            out[k] = f"{n}. {h.group(2)}"
    return [x for k, x in enumerate(out) if not (k > 0 and not x.strip() and not out[k - 1].strip())]


def head_lead(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """The asked head noun stands in the lead (the coordinator, 28 Dec 2026, run 7 B: REG-11 asked the RBI's KYC rules and a Retail Direct
    section led on "account"; PEQ-15 asked how PE funds exit and a lock-in FAQ led; one or two shared words were enough). When the leading
    Learn line (a FAQ too, unless it answers the question asked) holds asksubject.head_noun neither in its own heading or FAQ question nor in
    its first sentence, the first later Learn line that does leads in its place; with none, a lead that holds the head nowhere in its text
    goes (the honest line follows when nothing is left), up to three times. Pure: tested."""
    from .asksubject import head_noun, holds_head
    out, gone = list(lines), []
    head = head_noun(question)
    if not head or share_asked(question):
        return out, gone                                      # M6-13: a share asked is placed by share_lead, never by a shared word

    def parts(x: str) -> Tuple[str, str]:
        cut = _cite_at(x)
        said, cite = x[2:cut], x[cut:]
        where = re.search(r"›\s(.{2,300}?)\s·\s", cite)
        first = sentences(said, "A-Z₹0-9", ".!?")[0]
        return f"{where.group(1) if where else ''} {first}", said

    def learn(x: str) -> bool:
        return x.startswith("- ") and _LEARN_LINE in x and not x.rstrip().endswith(":")

    for _ in range(3):
        at = next((i for i, x in enumerate(out) if x.startswith("- ") and not x.rstrip().endswith(":")), None)
        if at is None or not learn(out[at]):
            break
        lead = out[at]
        fq = faq_question_of(lead)
        if fq and _faqlead_straight(question, fq):
            break
        own, said = parts(lead)
        if holds_head(own, head):
            break
        nxt = next((i for i in range(at + 1, len(out)) if learn(out[i]) and holds_head(parts(out[i])[0], head)
                    and not (faq_question_of(out[i]) and not _faqlead_straight(question, faq_question_of(out[i]))
                             and not holds_head(faq_question_of(out[i]) or "", head))), None)
        if nxt is not None:
            out.insert(at, out.pop(nxt))
            break
        if holds_head(said, head):
            break
        out.pop(at)
        gone.append(lead)
    return _tidy_learn(out) if gone else out, gone


_SHARE_ASK = re.compile(r"\b(?:what|how much|which)\s(?:share|part|portion|proportion|percentage|fraction)\sof\s((?:(?![?,]|\sand\s).){3,80}?)"
                        r"\s(?:comes?|came|is|are|was|were)\s(from|in)\s((?:(?![?,]|\sand\s).){2,60}?)(?=[?,]|\sand\s|$)", re.I)
_SHARE_FIGURE = re.compile(r"\d+(?:\.\d+)?\s?%[^.;]{0,60}\b(?:share|of\s(?:its|their|the)?\s?(?:revenue|sales|income|exports|output|profit))\b|"
                           r"\bshare\b[^.;]{0,60}\d+(?:\.\d+)?\s?%", re.I)


def share_asked(question: str) -> str:
    """The share a question asks, said as a noun ("What share of Indian pharma companies' revenue comes from US generics?" -> "the share of
    Indian pharma companies' revenue that comes from US generics"); "" when it asks none. Pure: tested."""
    m = _SHARE_ASK.search(question or "")
    return f"the share of {m.group(1).strip()} that {'comes from' if m.group(2).lower() == 'from' else 'is in'} {m.group(3).strip()}" if m else ""


def share_lead(lines: Sequence[str], question: str) -> List[str]:
    """M6-13 (the coordinator, 28 Dec 2026, point 3): asked a share (of revenue, of sales ...), a definition, risk or rule line never leads when
    the share is not in it. When the leading line holds no share figure, line one says the share asked is not held, and the nearest line
    that holds a share figure leads after that sentence, in the same line (else the leading line does); a risk or rule line leads only when
    no other line holds a figure. Pure: tested."""
    asked = share_asked(question)
    out = list(lines)
    at = next((i for i, x in enumerate(out) if x.startswith("- ") and not x.rstrip().endswith(":")), None)
    if not asked or at is None or _SHARE_FIGURE.search(out[at][:_cite_at(out[at])]):
        return out
    body = lambda i: out[i][2:_cite_at(out[i])]                       # noqa: E731
    # what is held must be about the asked part (the coordinator, 28 Dec 2026: revenue growth is not about the US at all): a share figure, or a
    # figure right after one of the part's own words ("US sales ranged from −23% to +25%")
    part = (_SHARE_ASK.search(question) or [None] * 4)[3] or ""
    words = [w for w in re.findall(r"[A-Za-z]{2,20}", part) if w.lower() not in ("the", "and", "of", "its", "their", "from", "in")]
    about = [re.compile(rf"\b{re.escape(w)}\b[^.;]{{0,80}}?[−+-]?\d+(?:\.\d+)?\s?%", 0 if w.isupper() else re.I) for w in words]
    near = next((i for i in range(at, len(out)) if out[i].startswith("- ") and (_SHARE_FIGURE.search(body(i)) or any(r.search(body(i)) for r in about))),
                None)
    if near is None:                                  # nothing held about it: the first half, and the page
        src = next((x for x in out if _SHARE_PAGE_CITE.search(x)), None)
        page = _SHARE_PAGE_CITE.search(src) if src else None
        # the coordinator (28 Dec 2026): in member text the page's name is the link, never a written-out address: the line keeps the page's cite
        where = (f"; FinLit Learn's page on {page.group(1).strip()} covers the sector " + src[_cite_at(src):].strip()) if page else ""
        out.insert(at, f"- FinLit doesn't hold {asked}{where}" + ("" if where else "."))
        return out
    if near != at:
        out.insert(at, out.pop(near))
    held = out[at][2:]
    if _COMMON_HEAD.match(held):
        held = held[:1].lower() + held[1:]
    out[at] = f"- FinLit doesn't hold {asked}; what it holds: " + held     # one sentence: the cite stays with the held figure
    return out


_SHARE_PAGE_CITE = re.compile(r"\(FinLit Learn: ([^›()\[\]]{3,80}?)\s›[^()]{0,160}?(finlitventures\.com/learn/[\w/-]{3,150})")
_COMMON_HEAD = re.compile(r"(?:The|A|An|Revenue|Sales|Profit|Profits|Growth|Exports|Imports|Output|Margins?|Its|Their|These|This|Net)\s[a-z0-9₹]")


_DEGREE = re.compile(r"^(\*\*[^*]{3,300}\*\*\s)?(Very|Highly|Largely|Mostly|Fairly|Quite|Extremely|Moderately|Not very)\.\s{1,3}(?=[A-Z])")
_HOW_ADJ = re.compile(r"\bhow\s([a-z]{4,20})\s(?:is|are|was|were)\b", re.I)
_LEAVING = re.compile(r"^(Leaving out|Excluding|Not counting)\s([^;]{3,160}?)(\sso that [^,;]{3,80})?,\s(?=[a-z₹0-9])")


def degree_lead(lines: Sequence[str], question: str) -> List[str]:
    """M6-1 (the coordinator, 28 Dec 2026, point 4): a leading FAQ answer that opens with a bare degree ("Very.") under "How concentrated is
    ...?" reads "Very concentrated: <its next sentence>", from the row's own words; a next sentence opening "Leaving out X so that Y, ..."
    keeps its main clause in line one, and "It leaves out X so that Y." follows. Pure: tested."""
    out = list(lines)
    at = next((i for i, x in enumerate(out) if x.startswith("- ") and not x.rstrip().endswith(":")), None)
    if at is None:
        return out
    line = out[at]
    cut = _cite_at(line)
    said, cite = line[2:cut], line[cut:]
    m = _DEGREE.match(said)
    adj = _HOW_ADJ.search(faq_question_of(line) or "") or _HOW_ADJ.search(question or "")
    if not m or not adj:
        return out
    rest = said[m.end():]
    nxt = sentences(rest, "A-Z₹0-9", ".!?")                                  # one linear splitter (CodeQL, #2873)
    first, after = (nxt[0] if nxt else ""), " ".join(nxt[1:])
    after = re.sub(r"(?:^|(?<=[.!?])\s)[^.!?]{1,300}…$", "", after).strip()  # a sentence cut off at the piece's length goes ("largest….")
    lv = _LEAVING.match(first)
    if lv:
        first = first[lv.end():]
        after = (f"It {'leaves out' if lv.group(1) != 'Not counting' else 'does not count'} {lv.group(2)}{lv.group(3) or ''}. " + after).strip()
    if re.match(r"(?:The|A|An|This|These|Its|Their)\s", first):
        first = first[:1].lower() + first[1:]                      # "Very concentrated: the 46 listed ..."
    out[at] = f"- {m.group(1) or ''}{m.group(2)} {adj.group(1).lower()}: {first}" + (f" {after}" if after else "") + cite
    return out


_RULE_LINE = re.compile(r"(?:,\s|›\s)(?:risks?|rules?|regulation|policy)\b|\bas FinLit's Glossary defines it\b|^- [^:]{0,80}\bmeans\b", re.I)


_FIG_YEAR = re.compile(r"(?<!Jan )(?<!Feb )(?<!Mar )(?<!Apr )(?<!May )(?<!Jun )(?<!Jul )(?<!Aug )(?<!Sep )(?<!Oct )(?<!Nov )(?<!Dec )"
                       r"\b(?:in|for|during|by|of)\s(?:FY\s?|calendar\s|the year\s)?(20\d{2})\b(?![-–/]\d)")


def _figure_year(line: str) -> Optional[int]:
    """The newest year a Learn line gives a figure for ("in 2019", "for 2025"), read before its cite; a source's month and year ("October
    2026") or a range ("2024-25") is no figure's year. None when it names none or holds no figure."""
    said = line[:_cite_at(line)]
    if not re.search(r"\d(?:[\d.,]*)\s?%|\d[\d.,]*\s(?:crore|lakh|billion|million|trillion)", said):
        return None
    years = [int(m.group(1)) for m in _FIG_YEAR.finditer(said)]
    return max(years) if years else None


_POINTS_BACK = re.compile(r"^(?:It|Its|They|Their|Them|This|These|That|Those|He|She|His|Her|Such|So|But|And|Also|Sources?:)(?:\b|\s)")


def answering_sentence_leads(lines: Sequence[str], question: str) -> List[str]:
    """In the leading Learn line, the sentence that answers leads (run 8, FIS-07: "India's General government deficit is among the larger
    ones ..." led, off what was asked, and the serve-time check dropped the line; its next sentence, "India's deficit was 7.8% and its debt
    76.5% of GDP in 2019.", answers): when the first sentence is off the question (ontopic) and a later one is on it, that sentence moves
    first, the others after it in order, words unchanged; never one that points back ("It ...", "Their ..."). Pure: tested."""
    from .ontopic import ON_TOPIC, on_topic
    out = list(lines)
    at = next((i for i, x in enumerate(out) if x.startswith("- ") and not x.rstrip().endswith(":")), None)
    if at is None or _LEARN_LINE not in out[at] or faq_question_of(out[at]):
        return out
    cut = _cite_at(out[at])
    said, cite = out[at][2:cut].rstrip(), out[at][cut:]
    parts = sentences(said, "A-Z₹0-9", ".!?")
    if len(parts) < 2 or on_topic(question, parts[0]) >= ON_TOPIC:
        return out
    if re.search(r":\s\d{1,2}\.$", parts[0]) and len(parts) > 2 and not re.search(r"\d", parts[1]) and len(parts[1].split()) <= 8:
        parts = parts[2:]                  # "Banks, Risks and who is most exposed: 5." and "Rising bond yields.": heading pieces, dropped whole
        if len(parts) < 2 or on_topic(question, parts[0]) >= ON_TOPIC:     # (#2873 review, point 4), never shuffled in front
            out[at] = "- " + " ".join(parts) + (" " + cite.lstrip() if cite.strip() else "")
            return out
    back = lambda x: bool(_POINTS_BACK.match(x)) or bool({"them", "it", "these", "those"} & set(re.findall(r"[a-z]+", " ".join(x.split()[1:5]))))  # noqa: E731
    hit = next((j for j in range(1, min(len(parts), 4)) if not back(parts[j]) and on_topic(question, parts[j]) >= 0.5), None)   # "follow them" (#2900 i)
    if hit is None:
        return out
    moved = [parts[hit]] + [x for j, x in enumerate(parts) if j != hit]
    out[at] = "- " + " ".join(moved) + (" " + cite.lstrip() if cite.strip() else "")
    return out


def newest_year_leads(lines: Sequence[str], question: str) -> List[str]:
    """The newest year FinLit holds leads (the coordinator, 28 Dec 2026, FIS-07: B72's comparison section gave India's debt "76.5% of GDP in
    2019" as line one, while the same doc's "At a glance" holds 84.3% for 2025). When a later Learn line from the SAME doc speaks of the
    question's subject and gives a figure for a newer year than the leading Learn line, it moves up to lead; nothing is taken out. A FAQ line
    is never moved or passed over (its own rules lead it). Pure: tested."""
    from .asksubject import speaks_of_question, subject
    out = list(lines)
    learn = [i for i, x in enumerate(out) if x.startswith("- ") and _LEARN_LINE in x and not x.rstrip().endswith(":")]
    if len(learn) < 2 or faq_question_of(out[learn[0]]):
        return out
    subj = subject(question)
    if not subj:
        return out
    lead = out[learn[0]]
    doc = re.search(r"finlitventures\.com(/learn/[^\s#),]+)", lead)
    y0 = _figure_year(lead)
    if not doc or y0 is None or not speaks_of_question(lead[:_cite_at(lead)], question, subj):
        return out
    best = None
    for i in learn[1:]:
        x = out[i]
        if faq_question_of(x) or f"finlitventures.com{doc.group(1)}" not in x:
            continue
        y = _figure_year(x)
        if y is not None and y > y0 and speaks_of_question(x[:_cite_at(x)], question, subj) and (best is None or y > best[1]):
            best = (i, y)
    if best is None:
        return out
    moved = out.pop(best[0])
    out.insert(learn[0], moved)
    return out


def subject_lead(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """The line that leads speaks of what was asked (the coordinator, 27 Dec 2026: no answer made of something else): while the first point is
    a Learn line that is no FAQ and carries no word of the question's subject (asksubject, a later clause counting), it goes, up to three
    times (CBK-14's cash reserve ratio was led by what banks said of loss provisions). A question with no readable subject keeps its lines. Pure: tested."""
    from .asksubject import speaks_of_question, subject
    out, gone = list(lines), []
    subj = subject(question)
    if not subj or subj.any:                              # only a Glossary term or a name: the rarest-words fallback can be a verb ("fall")
        return out, gone
    from .asksubject import speaks_of
    for _ in range(3):
        lead = next((x for x in out if x.startswith("- ") and not x.rstrip().endswith(":")), None)
        if lead is None or "(FinLit Learn:" not in lead or faq_question_of(lead) is not None:
            break
        said = lead[2:_cite_at(lead)]
        if speaks_of_question(said, question, subj) or any(speaks_of(said, type(subj)((w,), True)) for w in subj.words):
            break                                         # one word of the subject in it is enough to stand; none at all, it goes
        out.remove(lead)
        gone.append(lead)
    return out, gone


# the coordinator (28 Dec 2026, #2873 review, point 3): "How does UPI make money?" is not answered by UPI IPO applications, "Which sectors do
# foreign investors own the most?" not by the sector cut most, "What drives cement prices?" not by output growth: (asked, a line that holds it)
_MEASURES = (
    (re.compile(r"\b(?:make|makes|making|earn|earns|earning)\s(?:its\s|their\s)?(?:money|revenue|profits?)\b|\bhow\s(?:do|does)\s[^?]{2,40}?\searn\b|"
                r"\brevenue model\b", re.I),
     re.compile(r"\b(?:earns?|earning|earned|revenue|fees?|income)\b", re.I)),
    (re.compile(r"\b(?:drives?|driving|affects?|moves?|sets?|determines?)\s(?:the\s)?(?:[a-z]{3,20}\s)?prices?\b|\bwhy\s(?:are|is|do|does|have|has)\s"
                r"[a-z]{3,20}\sprices?\b", re.I),
     re.compile(r"\bpric(?:e|es|ing)\b", re.I)),
    (re.compile(r"\bown(?:s|ed)?\s(?:the\s)?most\b|\b(?:largest|biggest|highest)\s(?:holdings?|stakes?)\b", re.I),
     re.compile(r"\b(?:largest|biggest|highest|most)\s(?:[a-z]{2,20}\s){0,3}(?:holdings?|stakes?|share)\b|\bown(?:s)?\sthe\s(?:largest|most|biggest)\b", re.I)),
)


def measure_rule(question: str) -> Optional["re.Pattern[str]"]:
    """The words a line needs to speak of the verb or measure the question asks (_MEASURES), or None when it asks none of them."""
    return next((held for ask, held in _MEASURES if ask.search(question or "")), None)


_CAUSE = re.compile(r"\b(?:because|so|since|drives?|driven|driving|lifts?|lifted|raises?|raised|pushes?|pushed|depends?|follows?|set by|comes? from)\b", re.I)


def measure_said(rule: "re.Pattern[str]", text: str) -> bool:
    """Whether a text has a sentence that speaks of the asked measure; a price only with a figure, a date or a cause ("prices rose 4% as
    ..."), never a definition that names it ("the standard yardstick of a cement maker's pricing"). Pure."""
    strict = rule is _MEASURES[1][1]
    return any(rule.search(sent) and (not strict or _HELD_FIGURE.search(sent) or _CAUSE.search(sent))
               for sent in sentences(text))


def measure_lead(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """The asked verb or measure leads (the coordinator, 28 Dec 2026, #2873 review, point 3): for a question that asks how something earns,
    what drives a price, or who owns the most, a Learn line that speaks of it (in its own words, the cite aside) goes first; when none does,
    the Learn lines are taken out, and another line or the honest reply follows. Returns (lines, taken out). Pure: tested."""
    rule = measure_rule(question)
    if rule is None:
        return list(lines), []
    facts = [x for x in lines if x.startswith("- ") and not x.rstrip().endswith(":")]
    holds = [x for x in facts if measure_said(rule, x[2:_cite_at(x)])]
    if holds:
        first = holds[0]
        at = lines.index(first)
        lead = next((i for i, x in enumerate(lines) if x in facts), at)
        return list(lines[:lead]) + [first] + [x for x in lines[lead:] if x is not first], []
    from .asksubject import _FIRST_CLAUSE
    if len([c for c in _FIRST_CLAUSE.split(" ".join(str(question or "").split())) if c.strip(" ?.,")]) > 1:
        return list(lines), []                 # another clause asked ("..., and what are their margins?"): its lines stay
    gone = [x for x in facts if "(FinLit Learn:" in x or "FinLit Learn:" in x[_cite_at(x):]]
    return [x for x in lines if x not in gone], gone


_CLAUSE_STOP = frozenset("what when where which who whom how why is are was were be been the a an of now today currently and or do does did will "
                         "would can could in on at for to by it its this that there".split())


def answers_a_clause(question: str, pair: Dict[str, str]) -> bool:
    """Whether a FAQ's own question holds every word of one clause of a question of two or more ("What is the repo rate now and when is the
    next RBI meeting?": "When is the next RBI MPC, FOMC and ECB meeting?"), at least two of them, general words aside, and its answer a figure
    or a date: it answers that part (the coordinator, 28 Dec 2026, #2873 review, point 2 b). Pure: tested."""
    from .asksubject import GENERAL, _FIRST_CLAUSE, stem, words
    clauses = [c for c in _FIRST_CLAUSE.split(" ".join(str(question or "").split())) if c.strip(" ?.,")]
    if len(clauses) < 2 or not _HELD_FIGURE.search(str(pair.get("a") or "")):
        return False
    held = {stem(w) for w in words(str(pair.get("q") or ""))}
    for c in clauses:
        own = {stem(w) for w in words(c) if w.lower() not in _CLAUSE_STOP and not w.isdigit()}
        if len(own) >= 2 and own <= held and own - {stem(w) for w in GENERAL}:
            return True
    return False


def asks_a_part(question: str, pair: Dict[str, str]) -> bool:
    """Whether a FAQ's own question asks a part of the question asked, in other words (the coordinator, 27 Dec 2026: "What is the 10-year bond
    yield in India?" for "What is India's 10-year government bond yield today?"): every word of the FAQ's question stands in the question
    asked, and at most one word asked stands in neither the FAQ's question nor its answer (the part FinLit does not hold); or so for the first
    clause, a later clause being the part not held. Pure: tested."""
    return part_not_held(question, pair) is not None


_SOURCE_TAIL = re.compile(r"\s{1,3}(?:in|from|according to|per|by)\s{1,3}(?:the\s{1,3})?(?:latest\s{1,3}|last\s{1,3}|most recent\s{1,3})?"
                          r"(?:[A-Za-z-]{1,20}\s{1,3}){0,3}(?:survey|report|data|figures|release|estimates?)\s{0,3}\??$", re.I)
_GENERAL_VERBS = {"grow", "change", "happen", "show", "expect", "help", "open", "charge", "tell"}


_DATED_SAID = re.compile(r"\b(?:from|since|on|after|in)\s(?:\d{1,2}\s)?(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]{0,6}\s(?:19|20)\d{2}\b")


def part_not_held(question: str, pair: Dict[str, str]) -> Optional[str]:
    """For a FAQ asking a part of the question (asks_a_part): "" when the pair answers the whole, else the later clause it leaves unanswered
    ("how reliable are the official figures?"); None when the FAQ asks no part of it. Pure: tested."""
    from .asksubject import GENERAL, _FIRST_CLAUSE, speaks_of, stem, subject, words
    def own(text: str) -> set:
        base = [(w.lower(), re.sub(r"(?<=[a-z]{3})(?:ing|ed)$", "", w.lower())) for w in words(text) if not w.isdigit()]
        return {stem(b) for w, b in base if w not in GENERAL and not (b in GENERAL and b in _GENERAL_VERBS)}   # "growing" is "grow"; "funding" stays
    held, said = own(pair.get("q") or ""), own(pair.get("a") or "")
    if not held:
        return None

    def inner(text: str, left: set) -> bool:          # a word left over sits inside the FAQ's own phrase ("10-year government bond"),
        return all(inner_one(part, left) for part in re.split(r"[,;:?]", text))   # within its own clause, never at its head ("margin funding")

    def inner_one(text: str, left: set) -> bool:
        seq = [x for x in (own(w) for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9&'/-]*", text)) if x]
        flat = [next(iter(x)) for x in seq]
        toks = [w.lower() for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9&'/-]*", text) if own(w)]
        raw = re.findall(r"[A-Za-z0-9][A-Za-z0-9&'/-]*", text.lower())
        for k, w in enumerate(flat):
            if w not in left:
                continue
            at = raw.index(toks[k]) if toks[k] in raw else -1
            if at > 0 and raw[at - 1] in ("or", "and"):
                continue                                  # an alternative or an addition asked ("adding to or cutting"): the part not held
            if not (0 < k < len(flat) - 1 and flat[k - 1] in held and flat[k + 1] in held):
                return False
        return True

    def part(text: str) -> bool:
        asked = own(text)
        left = asked - held - said
        return held <= asked and len(left) <= 1 and inner(text, left)
    from .asksubject import places
    if places(question) != places(pair.get("q") or ""):
        return None                                       # another country asked than the FAQ's ("in the US" against India's)
    question = _SOURCE_TAIL.sub("?", question or "")       # where the figure comes from ("in the latest labour force survey") asks no other thing
    parts = _FIRST_CLAUSE.split(question or "", maxsplit=1)
    if not part(question) and not (len(parts) == 2 and part(_SOURCE_TAIL.sub("?", parts[0]))):
        return None
    if len(parts) == 2:                                   # a later clause the pair does not speak of is the part not held
        later = parts[1].strip()
        subj = subject(later)
        if branch_rules() and re.match(r"(?:and\s)?when\b", later, re.I) and _DATED_SAID.search(pair.get("a") or ""):
            return ""                                     # "when was it last changed": "6.00%, from 4 Dec 2026" says when (#2900 g)
        if subj and not any(speaks_of((pair.get("q") or "") + " " + (pair.get("a") or ""), type(subj)((w,), True)) for w in subj.words):
            return later                                  # not one of its words stands in the pair (CBK-20's band is its target: answered)
    return ""


WHICH_COMPANY = ("Which company do you mean? FinLit holds this for one company at a time, and the question names none. Name the company in the "
                 "question, or ask it from the company's page on FinLit, and FinLit AI will answer from its data.")


_X = r"((?!(?:its|their|this|that|these|those|the company's|the stock's|the fund's|good|ideal|healthy|bad|right|safe|normal|reasonable|high|low|fair)\b)[A-Za-z][\w/&%()-]{0,30}(?: [\w/&%()-]{1,30}){0,4}?)"
_MEANING_ASKED = re.compile(
    r"^what (?:is|are) (?:an? )" + _X + r"\s{0,2}(?:\?|,? and (?:how (?:is|are) (?:it|they) (?:worked out|calculated|computed|measured)|"
    r"why (?:does|do) (?:it|they) matter|what does it mean)\s{0,2}\??)$|"
    r"^what (?:is|are) " + _X + r",? and (?:how (?:is|are) (?:it|they) (?:worked out|calculated|computed|measured)|why (?:does|do) (?:it|they) "
    r"matter)\s{0,2}\??$|"
    r"^how (?:is|are) (?:an? )?" + _X + r" (?:worked out|calculated|computed)\s{0,2}\??$|"
    r"^what does " + _X + r" mean\s{0,2}\??$", re.I)


def meaning_asked(question: str) -> str:
    """The term a question asks the meaning of, "" for none (the coordinator, 28 Dec 2026: a question for a meaning is never asked back):
    "What is a/an X?", "What is X and how is it worked out / calculated / why does it matter?", "How is X worked out?", "What does X mean?";
    never "What is its dividend yield?", "What is the dividend yield?" or "What P/E does the company trade at?". Pure: tested."""
    m = _MEANING_ASKED.match(" ".join(str(question or "").split()))
    return next((g for g in m.groups() if g), "").strip() if m else ""


def meaning_formula_leads(lines: Sequence[str], question: str, company_line: str = "") -> List[str]:
    """With the explained answers on, a meaning asked that a company's FAQ would have led: that company's line goes, and the Glossary's
    meaning, with its formula where it has one, leads (the coordinator, 28 Dec 2026). No Glossary entry: only the company's line goes."""
    rest = [x for x in lines if x.startswith("- ") and x != company_line]
    t = _glossary_of(meaning_asked(question))
    if not t:
        return (["From FinLit Learn:"] + rest) if rest else []
    formula = str(t.get("formula") or "").strip().rstrip(".")
    meaning = str(t.get("meaning") or "").strip()
    meaning = meaning if meaning.endswith((".", "!", "?")) else meaning + "."
    line = f"- {t['term']}: {meaning}" + (f" {formula}." if formula else "") + f" (FinLit Glossary: {t['term']}, finlitventures.com/glossary#{t.get('id')})"
    return ["From FinLit Learn:", line] + [x for x in rest if "(FinLit Glossary: " + str(t["term"]) not in x]


_COMPANY_THING = re.compile(
    r"\b(?:owners?|owns|owned|promoters?|shareholders?|shareholding|management|managers?|ceo|cfo|md|chairman|board|directors?|"
    r"results?|earnings|sales|revenues?|profits?|margins?|ebitda|debt|borrowings?|plants?|factor(?:y|ies)|capacity|orders?|order book|"
    r"backlog|dividends?|p/?e|valuation|market cap\w{0,12}|share price|stock price|shares?|stock|guidance|capex|subsidiar(?:y|ies)|"
    r"auditors?|ratings?|customers?|clients?|casa|crar|cet1|capital adequacy|roce|roe|roa|npas?|liabilit(?:y|ies)|related-party|"
    r"annual report|brsr|accounts|track record|insiders?|peers?|estimates|analysts?|brokers?|filings?)\b|"
    r"\b(?:the|this|that|its|a) (?:company|bank|stock|firm|business|lender|insurer)(?:'s|’s)?\b|\bcompany(?:'s|’s)\b", re.I)


def company_thing_asked(question: str) -> bool:
    """Whether the question asks for a thing a company has (the coordinator, 28 Dec 2026, #2873): its owners, promoters, management,
    results, sales, profit, margin, debt, plants, orders, dividend, P/E, share price. A commodity's price, a sector, the economy, a market
    or a rule is never such a thing: "How are silver prices doing?" is never asked which company. Pure: tested."""
    return bool(_COMPANY_THING.search(str(question or "")))


async def company_faq_lead(gw: Any, lines: Sequence[str], question: str, until: float) -> bool:
    """Whether the line that would lead is a Learn FAQ whose own question names a company the question asked does not (the coordinator, 27 Dec
    2026: a company's FAQ never leads a question that names no company; COM-30 got La Opala's promoters). An unreadable company list means
    no: the answer stands."""
    asked = faq_question_of(next((x for x in lines if x.startswith("- ")), ""))
    if not asked or gw is None:
        return False
    from .companies import named_in
    try:
        theirs = await asyncio.wait_for(named_in(gw, asked), timeout=max(0.5, until - time.monotonic()))
        ours = await asyncio.wait_for(named_in(gw, question), timeout=max(0.5, until - time.monotonic())) if theirs else []
    except Exception:
        log.warning("ask ladder: the companies a FAQ names could not be read", exc_info=True)
        return False
    theirs = [s for s in theirs if not exchange_as_exchange(asked, s)]
    return bool(theirs) and not ours


EXCHANGES = ("NSE", "BSE", "MCX")


def _exchange_patterns(sym: str) -> Tuple["re.Pattern[str]", "re.Pattern[str]"]:
    """(the exchange named, the company named) for one of EXCHANGES: built once, here, from the fixed tuple only."""
    return (re.compile(rf"\b{sym}\b"),
            re.compile(rf"\b{sym}(?:'s|’s)?\s+(?:ltd|limited|shares?|stock|share price|results?|profits?|revenue|earnings|dividends?|ipo|q[1-4]|"
                       rf"quarter\w*|market cap\w*|valuation)\b|\b(?:shares?|stock|results?|profits?|revenue|earnings) of {sym}\b|"
                       r"\bmulti commodity exchange of india (?:ltd|limited)\b|"
                       # ANSWER-FORMAT via the coordinator (28 Dec 2026): a company's margin ("MCX's operating margin", "BSE margin", "NSE's net
                       # profit margin") is the company; a trading margin ("margin on MCX gold futures", "MCX margin requirement") stays the exchange
                       rf"\b{sym}(?:'s|’s)?\s+(?:(?:operating|net|net profit|profit|ebitda|pat|gross)\s+)?margins?\b"
                       r"(?!\s(?:requirements?|money|rules?|calls?|trading|funding|obligations?|on|for)\b)|"
                       rf"\b(?:operating|net|net profit|profit|ebitda|pat|gross) margins? of {sym}\b", re.I))


_EXCHANGE_RX = {sym: _exchange_patterns(sym) for sym in EXCHANGES}


def exchange_as_exchange(text: str, symbol: str) -> bool:
    """Whether a text names a listed exchange (BSE, MCX; NSE) as an exchange, not as the company (the coordinator, 27 Dec 2026, 21:46: MKT-27
    was asked "Which company do you mean?" for "What is the difference between NSE and BSE?"): the company only where its full name, or its
    shares, stock, results or figures stand by it ("BSE share price", "How were BSE's results?", "the shares of MCX"). No pattern is built from
    the symbol: the three exchanges' patterns are made once (_EXCHANGE_RX); any other symbol is False. Pure: tested."""
    pats = _EXCHANGE_RX.get(str(symbol or "").upper())
    if pats is None or not pats[0].search(text or ""):
        return False
    return not pats[1].search(text or "")


PLACES = frozenset("""andhra pradesh|arunachal pradesh|assam|bihar|chhattisgarh|goa|gujarat|haryana|himachal pradesh|jharkhand|karnataka|kerala|
madhya pradesh|maharashtra|manipur|meghalaya|mizoram|nagaland|odisha|orissa|punjab|rajasthan|sikkim|tamil nadu|telangana|tripura|uttar pradesh|
uttarakhand|west bengal|delhi|jammu and kashmir|kashmir|ladakh|puducherry|chandigarh|mumbai|bombay|kolkata|calcutta|chennai|madras|bengaluru|
bangalore|hyderabad|ahmedabad|pune|surat|jaipur|lucknow|kanpur|nagpur|indore|bhopal|patna|kochi|cochin|coimbatore|vadodara|baroda|mysore|
mysuru|madurai|visakhapatnam|noida|gurgaon|gurugram""".replace("\n", "").split("|"))
_PLACE_RX = re.compile(r"\b(" + "|".join(sorted((re.escape(p) for p in PLACES), key=len, reverse=True)) + r")(?:'s|\u2019s)?\b", re.I)
_ECONOMY_ASKED = re.compile(r"\b(?:inflation|cpi|wpi|gdp|gsdp|economy|economic|growth rate|prices?|budget|fiscal|deficit|debt|jobs?|employment|"
                            r"unemployment|wages?|population|per capita|income|tax(?:es)?|revenue|spending|rainfall|power demand)\b", re.I)


def place_as_place(question: str, symbol: str, names: Sequence[str] = ()) -> bool:
    """#2900 (the coordinator, 28 Dec 2026): a state's or city's name in a question about the economy (inflation, GDP, prices, budget, jobs)
    is a place, never a company ("What is Kerala's inflation now?" is never Kerala Ayurveda), unless the company's full name (one of `names`,
    two words or more) or its symbol stands in the question. With the explained answers on only. Pure: tested."""
    if not branch_rules():
        return False
    q = str(question or "")
    place = _PLACE_RX.search(q)
    if not place or not _ECONOMY_ASKED.search(q):
        return False
    if symbol and re.search(r"\b" + re.escape(str(symbol)) + r"\b", q):
        return False
    low = " " + " ".join(re.findall(r"[a-z0-9&]+", q.lower())) + " "
    # a name of the company's that is only the place ("Tamil Nadu", a loose key of Tamil Nadu Newsprint) is no full name of it
    return not any(len(n.split()) >= 2 and " ".join(n.lower().split()) not in PLACES and f" {n.lower()} " in low for n in names if n)


def _at_words(text: str, name: str) -> List[int]:
    """Where `name` stands in `text` as whole words, case aside: string operations only, no pattern built from it. Pure."""
    low, want, out, at = text.lower(), name.lower(), [], 0
    while want:
        at = low.find(want, at)
        if at < 0:
            break
        end = at + len(want)
        if (at == 0 or not low[at - 1].isalnum()) and (end >= len(low) or not low[end].isalnum()):
            out.append(at)
        at = end
    return out


def _place_said(text: str, name: str) -> bool:
    """Whether a line speaks of the place itself: its name as whole words, never only as the start of a company's name ("Tamil Nadu
    Newsprint" is a company; "the Tamil Nadu government" is the place's). Pure."""
    hits = _at_words(text, name)
    def company(at: int) -> bool:
        rest = text[at + len(name):]
        return len(rest) > 2 and rest[0] == " " and rest[1].isupper() and rest[2].islower()
    return bool(hits) and not any(company(at) for at in hits)


def place_lines(question: str, lines: Sequence[str], searched: Sequence[str] = ()) -> Optional[Tuple[str, List[str]]]:
    """#2900 (the coordinator, 28 Dec 2026): a state's or city's economy asked ("What is Kerala's inflation now?") that no line holds for
    that place: ("FinLit doesn't hold inflation for Kerala.", India's figure after it, named as India's). None when the question names no
    place, asks no economy measure, or a line already speaks of that place. Pure apart from the pack: tested."""
    q = " ".join(str(question or "").split())
    place, measure = _PLACE_RX.search(q), _ECONOMY_ASKED.search(q)
    if not place or not measure:
        return None
    name = place.group(1)
    if any(x.startswith("- ") and _place_said(x[2:_cite_at(x)], name) for x in lines):
        return None                                       # (the place itself, never inside a company's name: "Tamil Nadu Newsprint")
    what = measure.group(0)
    what = what if what.isupper() else what.lower()
    gap = f"FinLit doesn't hold {what} for {' '.join(w.capitalize() if w != 'and' else w for w in name.split())}."
    india_q = f"What is India's {what}?"
    page = page_lead_line(india_q)
    base = ["From FinLit Learn:", page] if page else ["From FinLit Learn:"] + [x for x in lines if x.startswith("- ")]
    india = [x for x in level_now_leads(base, searched, india_q.rstrip("?") + " now?") if x.startswith("- ")]
    if not india:
        return gap, []
    first = india[0]
    if not re.search(r"\bIndia(?:'s|\u2019s|n)?\b", first[2:_cite_at(first)]):
        first = "- India: " + first[2:]                 # named as India's, never read as the place's
    return gap, ["From FinLit Learn:", first]


_ASKS_COMPANIES = re.compile(r"\b(?:compan(?:y|ies)|stocks|firms|makers|players|leaders|lenders|banks|insurers|who)\b", re.I)


async def company_line_lead(gw: Any, lines: Sequence[str], question: str, until: float) -> Tuple[List[str], List[str]]:
    """A line about a company never leads a question that names none (the coordinator, 27 Dec 2026: "holiday" is not Wonderla Holidays): the
    line that would lead goes while it names a listed company (companies.named_in, the finder's own rule: the full name or the symbol) and
    the question's subject stands in it only inside that company's name, up to three times. A FAQ pair is judged by closest_on_subject, never
    here; an industry line naming its makers (ACC in a cement answer) or an agency sharing a symbol (the BLS) speaks of the subject without
    the name and stands. An unreadable company list keeps the lines. Returns (lines, taken out)."""
    out = list(lines)
    gone: List[str] = []
    if gw is None or _ASKS_COMPANIES.search(question or ""):
        return out, gone                                  # a question that asks which companies: their lines are the answer (M6-28)
    from .asksubject import speaks_of_question, subject
    subj = subject(question)
    if not subj:
        return out, gone
    from .companies import load, named_in
    try:
        if await asyncio.wait_for(named_in(gw, question), timeout=max(0.5, until - time.monotonic())):
            return out, gone
        for _ in range(3):
            lead = next((x for x in out if x.startswith("- ") and not x.rstrip().endswith(":") and faq_question_of(x) is None), None)
            if lead is None or "(FinLit Learn:" not in lead:
                break                                     # only a Learn line: the member's own holdings, a card or a desk line are what was asked
            said = lead[2:_cite_at(lead)]
            syms = await asyncio.wait_for(named_in(gw, said), timeout=max(0.5, until - time.monotonic()))
            if not syms:
                break
            names, _ = await load(gw)
            if speaks_of_question(without_names(said, [k for k, s, _ in names if s in syms] + list(syms)), question, subj):
                break
            out.remove(lead)
            gone.append(lead)
    except Exception:
        log.warning("ask ladder: the companies a line names could not be read; the lines stand", exc_info=True)
        return list(lines), []
    return out, gone


def without_names(text: str, keys: Sequence[str]) -> str:
    """The text with the given company names (name keys or symbols, as companies.norm writes them) taken out. Pure: tested."""
    from .companies import norm
    out = f" {norm(text)} "
    for k in sorted({norm(x) for x in keys if x}, key=len, reverse=True):
        out = out.replace(f" {k} ", " ")
    return out.strip()


class _Unnamed(Exception):
    """Raised inside no_model to go straight to the honest reply."""


def one_unnamed(question: str, who: Sequence[str]) -> bool:
    """A question about one company's own figures that names no company (and has no page company). Pure: tested."""
    return not who and bool(_ONE_UNNAMED.search(question or ""))


# The coordinator (29 Dec 2026, 17:01 IST): "What is its dividend yield?" with no company in the question, the page or the chat asks which
# company; a pronoun is never answered by a row (either switch).
_PRONOUN_ASKED = re.compile(r"\b(?:[Ii]ts|[Tt]heir|[Tt]hem|(?:[Ii]t|[Tt]hey) (?:have|has|had|pay|pays|paid|earn|earns|own|owns|report|reports|"
                            r"make|makes|sell|sells|trade|trades|doing|owe|owes|borrow|borrowed|grow|grew))\b")
# case kept: "IT company shares" is the sector (BHA-141); "it" only as a company's subject ("How much debt does it have?"), never the dummy
# "it" of "How long does it take to get money after selling shares?" (the coordinator, 19:35 IST)


def pronoun_unnamed(question: str, who: Sequence[str]) -> bool:
    """A company's thing asked of "it", "its" or "they" with no company in the question, the page or the chat. Pure: tested."""
    q = " ".join(str(question or "").split())
    m = _PRONOUN_ASKED.search(q)
    if who or not m or not company_thing_asked(q) or meaning_asked(q) or _ANTECEDENT.search(" ".join(q.split()[1:])):
        return False
    if re.search(r"\b(?:does|did|do) it mean\b|\bit means\b", q, re.I):
        return False                                  # "What does it mean when ...": no company meant
    if any(len(w) > 1 and w.isupper() for w in re.findall(r"[A-Za-z]+", q[:m.start()])):
        return False                                  # "What did SEBI change at its latest board meeting?": SEBI is named (NEW-10)
    before = re.findall(r"[A-Za-z']+", q[:m.start()].lower())
    return not any(w in ("a", "an", "the") or (w.endswith("s") and len(w) > 3 and w not in _BEFORE_PRONOUN) for w in before)
    # nothing named before it ("What is its P/E?", "How much debt does it have?"), not "What does a bank earn on its loans?"


_BEFORE_PRONOUN = frozenset("does has was is sales assets earnings results".split())


_ANTECEDENT = re.compile(r"\b[A-Z][a-z][\w&.-]*|,| and | of (?:the|a|an) ")   # "the P/E of the Nifty 50, and is it high?": "it" is named


def _bare_card(lines: Sequence[str], reads: Sequence[Tuple[str, Dict[str, Any], Any]], who: Sequence[str]) -> Optional[str]:
    """The symbol when the reply would show one named company's card and nothing else (the bare price card), else None. OWN-AI's review: judged
    on what is shown, not on what was read (a document search whose every line the gates dropped stays in `used`), and only when exactly one
    company is named. Pure: tested."""
    syms = list(dict.fromkeys(str(x) for x in who if x))
    if len(syms) != 1:
        return None
    env = next((_env(t) for n, a, t in reads if n == "get_company_card" and str((a or {}).get("symbol") or "") == syms[0]), None)
    if not env or not isinstance(env.get("data"), dict):
        return None
    shown = set(card_lines(env["data"], env.get("asOf")))
    facts = [x for x in lines if x.strip()]
    return syms[0] if facts and all(x in shown for x in facts) else None


async def no_model(gw: Any, question: str, *, named: Sequence[str] = (), symbol: Optional[str] = None,
                   reads: Sequence[Tuple[str, Dict[str, Any], Any]] = (), intro: str = DATA_INTRO, seconds: float = FALLBACK_SECONDS,
                   read_more: bool = True) -> Dict[str, Any]:
    """Rungs 3 and 4 (_no_model); with the explained answers on, the member's text without FinLit's bookkeeping (the coordinator, 27 Dec
    2026, 17:48, point 4: answergeneral.member_words)."""
    from . import explain
    own = branch_rules() and not named and not symbol     # read once: _rungs sets the answer's switch on the way (it may differ from a stale one)
    plain, row = question, ""
    if own:
        from .askedas import asked_as             # the asked-as layer (the coordinator, 29 Dec 2026, A): another wording of a held row is
        plain = depends_plain(doing_plain(latest_plain(question)))   # that row's own question, asked first; company and data paths are ahead
        row = asked_as(plain)
        question, row = row, (row if row != plain else "")
        if not row and not pronoun_unnamed(plain, []):
            question, row = await _meaning_row(plain, question)   # words took no row: the meaning search's (#2925), same gates
    asked, rest = question, ""
    if own and not row:
        split = meaning_first(plain)
        if split:                                          # "What is a T-bill and who can buy it?": the meaning leads, the rest is named
            first, later = split                           # (the coordinator, 30 Dec 2026, point 5)
            from .askedas import asked_as as _asked_as
            took = _asked_as(first)
            q1, r1 = (took, took) if took != first else await _meaning_row(first, first)
            if r1:                                         # a held row asks the first part (a Glossary term is the designed answer's)
                question, row, rest = q1, r1, later
    got = await _no_model(gw, question, named=named, symbol=symbol, reads=reads, intro=intro, seconds=seconds, read_more=read_more)
    if rest and isinstance(got, dict) and isinstance(got.get("text"), str) and not str(got["text"]).startswith("FinLit doesn't hold"):
        from .answergeneral import part_line, rest_line
        head, sep, tail = str(got["text"]).partition("\n")
        line = rest_line(rest, str(row or ""), head) if branch_rules() else part_line(rest, asked)
        if line:                                       # the part not held, named on line one; one the meaning answers, nothing (point 5)
            got["text"] = head.rstrip() + " " + line + sep + tail
    if own and row and isinstance(got, dict) and isinstance(got.get("text"), str) and not str(got["text"]).startswith("FinLit doesn't hold"):
        line = better_line(plain, row)
        if line:                                       # "is gold etf better than physical gold": the comparison row, never which is better
            head, sep, tail = str(got["text"]).partition("\n")
            got["text"] = head.rstrip() + " " + line + sep + tail
    if (not row and own and isinstance(got, dict)
            and (got.get("rung") == "have" or str(got.get("text") or "").startswith("FinLit doesn't hold an answer"))):
        again = await _row_last_try(plain, question)   # "doesn't hold an answer" only after the asked-as row and the row's own words were tried
        if again:                                      # (the coordinator, 29 Dec 2026, 18:58 IST): the economy pages or #2900's rules found nothing
            got2 = await _no_model(gw, again, named=named, symbol=symbol, reads=reads, intro=intro, seconds=seconds, read_more=read_more)
            if isinstance(got2, dict) and got2.get("rung") != "have" and not str(got2.get("text") or "").startswith("FinLit doesn't hold"):
                got, row, question = got2, again, again
    if own and not row and isinstance(got, dict) and str(got.get("text") or "").startswith("FinLit doesn't hold"):
        held_row = await _attribute_row(plain)    # "doesn't hold X's period" never goes out when a near row's answer states it (6b)
        if held_row:
            got2 = await _no_model(gw, held_row, named=named, symbol=symbol, reads=reads, intro=intro, seconds=seconds, read_more=read_more)
            if isinstance(got2, dict) and not str(got2.get("text") or "").startswith("FinLit doesn't hold"):
                got, row, question = got2, held_row, held_row
    if own and row and isinstance(got, dict):
        attribute_lead(plain, row, got)           # "what is sovereign gold bond maturity period": the row's sentence on its period leads
    if row and isinstance(got, dict):
        got["asked_as"] = row                     # the document is made for the row's own question too (api), as word for word
    elif own and isinstance(got, dict) and (nearest_unasked(question, got) or why_by_label(plain, got) or await _meaning_vetoed(plain, got)):
        text, links = have_text(question, [], written=intro != DATA_INTRO_NO_MODEL, opener=_have_opener(question))
        got = {"rung": "have", "text": text, "calls": [], "tools": [], "pages": links}   # a nearest row of another verb or event: honest
    if explain.on() and isinstance(got, dict) and isinstance(got.get("text"), str):
        from .answergeneral import member_words
        got["text"] = plain_unheld(cap_line_one(no_fragment_lead(_no_bold_lead(_no_dash(_no_heading_lead(member_words(got["text"]))), question))))
        if branch_rules():
            got["text"] = held_named_kept(read_line_figure(got["text"]))
            if _BARE_UNHELD.match(got["text"].strip()):
                text, links = have_text(question, [], written=intro != DATA_INTRO_NO_MODEL, opener=_have_opener(question))
                got = {**got, "rung": "have", "text": text, "pages": links}   # never "FinLit doesn't hold the risk." alone (19:35 IST)
            if str(got.get("text") or "").startswith("FinLit doesn't hold") and not named and not symbol:
                got["text"] = academy_pointer(question, got["text"])
            from .advice import advice_intent, general_moment
            from .answergeneral import NOT_ADVICE as _NO_ADVICE
            if own and general_moment(plain, advice_intent(plain)) and _NO_ADVICE not in str(got.get("text") or ""):
                got["text"] = str(got.get("text") or "").rstrip() + "\n\n" + _NO_ADVICE    # investing in general: the no-advice line last
            if own and str(got.get("text") or "").startswith(NOT_HELD_ANSWER) and not got.get("followups"):
                near = await _near_offered(plain)
                if near:
                    got["followups"] = near           # the nearest held questions, offered after the honest line (30 Dec 2026, point 2)
    return got


NOT_HELD_ANSWER = "FinLit doesn't hold an answer to this question."

_SECTION_LABEL = re.compile(r"^(?:- )?(?:\*\*)?[A-Z][A-Za-z0-9&' -]{1,40}, (?:[a-z][a-z' -]{1,30}):(?:\*\*)? ")
_WHY_ASKED = re.compile(r"^\s{0,3}why\b", re.I)


def why_by_label(question: str, got: Dict[str, Any]) -> bool:
    """A "why" question whose reply opens with a page's section label ("Banks, growth drivers: ...") is answered by no row on its cause:
    the honest line, with the nearest held questions offered (the coordinator, 30 Dec 2026, 12:09 IST, point 5). Pure: tested."""
    text = str(got.get("text") or "")
    two = re.search(r",? and (?:what|how|why|which|is|are|does|do)\b", str(question or ""), re.I)
    return bool(_WHY_ASKED.match(question or "") and not two and got.get("rung") == "data" and _SECTION_LABEL.match(text))


_ATTRIBUTES = (
    (re.compile(r"\b(?:maturity|tenure|term|duration|lock-?in|how long)\b", re.I),
     re.compile(r"\b(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty)[- ](?:years?|months?|days?)\b"
                r"|\bmatur\w{0,4}\b|\block-?in\b", re.I)),
    (re.compile(r"\b(?:interest rate|coupon|yield)\b", re.I), re.compile(r"\d(?:\.\d{1,2})?\s?%|\bper cent\b", re.I)),
    (re.compile(r"\b(?:minimum|maximum|limit)\b", re.I), re.compile(r"\b(?:minimum|maximum|at least|up to|limit)\b", re.I)),
)


def attribute_lead(question: str, row: str, got: Dict[str, Any]) -> None:
    """"What is X's Y" / "X maturity period" taken as the row "What is X?": the row's own sentence on Y leads, line one of the text and of
    its FAQ piece, the rest after it in order (the coordinator, 30 Dec 2026, 12:09 IST, point 6). Nothing changes when the row's question
    asks Y itself or no sentence of its answer says Y."""
    for asked, cue in _ATTRIBUTES:
        if not asked.search(question or "") or asked.search(row or ""):
            continue
        text = str(got.get("text") or "")
        moved = cue_first(text, cue)
        if moved == text:
            return
        got["text"] = moved
        for p in got.get("pieces") or []:
            if isinstance(p, dict) and p.get("kind") == "faq":
                p["text"] = cue_first(str(p.get("text") or ""), cue)
                break
        return


_LEANS_BACK = re.compile(r"^\s{0,3}(?:it|its|they|their|this|these|that|those|also|both)\b|^\s{0,3}\w{1,20} also\b", re.I)


def attribute_doc(doc: Optional[Dict[str, Any]], asked: str, row: str) -> Optional[Dict[str, Any]]:
    """The document of a row taken for "What is X's Y" with the point that says Y as its line one, and the row's own line one as the first
    point (the coordinator, 30 Dec 2026, 12:09 IST, point 6). The document as it is when Y is the row's own question, line one says it,
    no point says it, or the check refuses the change. Pure: tested."""
    from . import answerdoc as D
    if not doc or not asked:
        return doc
    cue = next((c for a, c in _ATTRIBUTES if a.search(asked) and not a.search(row or "")), None)
    blocks = list(doc.get("blocks") or [])
    verdict = next((b for b in blocks if b.get("kind") == "verdict"), None)
    cells = doc.get("cells") or {}
    shown = lambda t: re.sub(r"\{([a-z]{1,12}\.\d{1,3})\}",              # noqa: E731  a cell read as it shows ("{held.1}" is "2.50%")
                             lambda m: str((cells.get(m.group(1)) or {}).get("display") or m.group(0)), t)
    if cue is None or verdict is None or cue.search(shown(str(verdict.get("text") or ""))):
        return doc                                # line one already gives the kind of figure asked ("PPF ... 7.1%"): it stands
    for bi, b in enumerate(blocks):
        if b.get("kind") != "points":
            continue
        items = list(b.get("items") or [])
        for ii, it in enumerate(items):
            claim = str(it.get("claim") or "")
            if not cue.search(shown(claim)) or _LEANS_BACK.match(claim):
                continue                          # never a point that leans on the one before ("It also lists the RD at 6.7%")
            line = re.sub(r"[;,:]\s*$", ".", claim.strip())
            rest = str(it.get("meaning") or "").strip()
            new_items = items[:ii] + [{"claim": str(verdict.get("text") or ""), "plain": True}] \
                + ([{"claim": rest[:1].upper() + rest[1:], "plain": True}] if rest else []) + items[ii + 1:]
            out = {**doc, "blocks": [({**x, "text": line} if x is verdict else ({**x, "items": new_items[:D.POINTS_MOST]} if j == bi else x))
                                     for j, x in enumerate(blocks)]}
            return out if not D.validate(out) else doc
    return doc


def cue_first(text: str, cue: "re.Pattern[str]") -> str:
    """The first paragraph's sentences with the first one the cue matches put first; a cited tail and a question in bold stay in place.
    The text as it is when its first sentence already says it or none does. Pure: tested."""
    head, sep, tail = str(text or "").partition("\n")
    q = re.match(r"^(?:- )?\*\*[^*]{1,300}\*\*\s", head)
    pre, body = (head[:q.end()], head[q.end():]) if q else ("", head)
    cite = re.search(r"\s\((?:FinLit|Source)[^()]{0,400}\)\s*$", body)
    body, end = (body[:cite.start()], body[cite.start():]) if cite else (body, "")
    parts = re.split(r"(?<=[.!?])\s(?=[A-Z])", body.strip())
    lines = [ln for ln in tail.split("\n")]
    if parts and cue.search(parts[0]):
        return text
    at = next((i for i, x in enumerate(parts) if cue.search(x) and not _LEANS_BACK.match(x)), None)
    if at is not None:
        parts = [parts[at], *parts[:at], *parts[at + 1:]]
        return pre + " ".join(parts) + end + sep + tail
    for i, ln in enumerate(lines):                  # the sentence is a point below line one: it leads, line one follows it
        x = re.sub(r"^\s{0,3}-\s", "", ln)
        if ln.strip().startswith("- ") and cue.search(x):
            first = re.split(r"(?<=[.!?])\s(?=[A-Z])", x.strip())
            hit = next((s for s in first if cue.search(s) and not _LEANS_BACK.match(s)), "")
            if not hit:
                break
            rest = " ".join(s for s in first if s != hit)
            lines[i] = ("- " + rest) if rest else ""
            return pre + hit + " " + " ".join(parts) + end + sep + "\n".join(x for x in lines if x != "")
    return text


def better_line(question: str, row: str) -> str:
    """For "is X better than Y" answered by a comparison row: "FinLit doesn't say which is better.", naming a side its comparison does not
    cover ("; its comparison does not cover physical gold") (the coordinator, 30 Dec 2026, 12:09 IST, point 3); "" for any other question.
    Pure over the pack: tested."""
    from .askedas import _answer_of, _norm, _stands_in, compare_sides
    from .wholeanswer import held_answer
    sides = compare_sides(question)
    if not sides or not sides[2]:
        return ""
    found = held_answer(row)
    concept = " ".join(a for (_, r), a in _answer_of().items() if r == _norm(row))
    said = f"{row} {found[4] if found else ''} {concept}"
    from .askedas import stems
    near = f"{row} " + re.split(r"(?<=[.!?])\s", f"{found[4] if found else concept} ", maxsplit=1)[0]   # the row and its first sentence
    said_stems = stems(near) | frozenset(re.findall(r"[a-z]{2,30}", near.lower()))
    out = [x for x in sides[:2] if not _stands_in(re.sub(r"^(?:an?|the|my)\s", "", x), said)
           and not _stands_in(re.sub(r"^(?:an?|the|my)\s", "", x) + "s", said)
           and not _side_said(x, said_stems)]                                     # "an fd": "fixed deposit"
    return "FinLit doesn't say which is better" + (f"; its comparison does not cover {' or '.join(out)}." if out else ".")


def _side_said(side: str, said: FrozenSet[str]) -> bool:
    """Whether every word of a compared side is said, by stem or as written ("an fd" in "a fixed deposit"; "physical gold" needs "physical")."""
    from .askedas import _STOP, _said_has, stems
    words = {w for w in re.findall(r"[a-z]{2,30}", side.lower()) if w not in _STOP}   # "physical" counts here
    if not words:
        return False
    return all(_said_has(w, said) or any(_said_has(x, said) for x in stems(w)) for w in words)


async def _attribute_row(plain: str) -> str:
    """For an attribute asked ("sovereign gold bond maturity period"), the nearest served Learn row, at askedas.LOW_FLOOR or nearer, whose
    answer states the attribute and whose question or answer names every other word asked; "" without one (the coordinator, 30 Dec 2026,
    15:44 IST, 6b). Never raises."""
    try:
        from . import meaning
        from .askedas import LOW_FLOOR, _head_missing
        if not any(a.search(plain) for a, _c in _ATTRIBUTES) or not meaning.available():
            return ""
        for kind, page, row, score in await meaning.nearest(plain, 8, kinds=["asked_as", "faq"]):
            if score < LOW_FLOOR:
                break
            r = " ".join(str(row).split()).lower()
            if _faq_rows(lambda x, r=r: " ".join(x.split()).lower() == r) and not _head_missing(plain, page, row):
                return str(row)
    except Exception:  # noqa: BLE001
        return ""
    return ""


async def _near_offered(plain: str) -> List[str]:
    """askedas.near_offered on the meaning search's nearest Learn rows; [] without the search or on anything that goes wrong."""
    try:
        from . import meaning
        from .askedas import near_offered
        if not meaning.available():
            return []
        rows = await meaning.nearest(plain, 12, kinds=["asked_as", "faq"])
        def served(row: str) -> bool:
            r = " ".join(row.split()).lower()
            return bool(_faq_rows(lambda x: " ".join(x.split()).lower() == r))
        return near_offered(plain, rows, served)
    except Exception:  # noqa: BLE001
        return []


_READ_LEAD = re.compile(r"^[^:\n]{1,160}, how to read it: ", re.I)


_FNO_ASKED = re.compile(r"\b(?:futures?|f ?& ?o|derivatives?|(?:call|put|stock|index|nifty) options?|options? (?:trading|contracts?|premiums?|"
                        r"expiry|buyers?|sellers?|writers?|buying|selling|writing))\b", re.I)   # never "what are my options"
_RISK_ASKED = re.compile(r"\b(?:risks?|risky|loss|losses|lose|losing|dangerous|safe)\b", re.I)
ACADEMY = "finlitventures.com/learn/fno-academy"


def academy_pointer(question: str, text: str) -> str:
    """The honest reply to a futures-and-options question, with what FinLit's F&O Academy holds (the coordinator, 29 Dec 2026: check that
    the Academy does not answer it before "doesn't hold" goes out): a question on the risk leads with the Academy's own risk line, cited, in
    place of the "doesn't hold" line; any other keeps the honest line and names the Academy's lessons. Any other question: the text as it is."""
    q = " ".join(str(question or "").split())
    if not _FNO_ASKED.search(q):
        return text
    first, sep, rest = str(text or "").partition("\n")
    pointer = f"FinLit's F&O Academy explains futures and options lesson by lesson, with quizzes: {ACADEMY}"
    line = academy_risk(q)
    if line:
        return f"{line} (FinLit F&O Academy · {ACADEMY})\n\n{pointer}"
    return first + "\n" + pointer + (sep + rest if rest else "")


def academy_risk(question: str) -> str:
    """The F&O Academy's own risk line for a futures-and-options question on the risk, without its "education only" tail; "" otherwise."""
    q = " ".join(str(question or "").split())
    if not (_FNO_ASKED.search(q) and _RISK_ASKED.search(q)):
        return ""
    try:
        from ..seo import _data_file
        risk = str(_data_file("fno_academy.json").get("risk") or "")
    except Exception:  # noqa: BLE001
        return ""
    return re.split(r"(?<=\.)\s(?=This lesson\b)", risk, maxsplit=1)[0].strip()


_BARE_UNHELD = re.compile(r"^FinLit doesn't hold (?!an answer)[^.\n]{1,80}\.$")
_UNHELD_CLAUSE = re.compile(r"[;,]?\s{0,3}FinLit doesn't hold (?:a |an |the )?([^.;\n]{2,60})\.")


def held_named_kept(text: str) -> str:
    """A "FinLit doesn't hold a multicap fund." clause inside a reply that explains Multi Cap is wrong: the clause goes when the thing it
    names is in the reply's own words, spaces and hyphens aside (the coordinator, 29 Dec 2026, 19:35 IST). Pure: tested."""
    out = str(text or "")
    for m in list(_UNHELD_CLAUSE.finditer(out)):
        key = re.sub(r"[^a-z0-9]", "", re.sub(r"\b(?:funds?|shares?|stocks?|schemes?)\b", "", m.group(1).lower()))
        rest = re.sub(r"[^a-z0-9]", "", (out[:m.start()] + out[m.end():]).lower())
        if len(key) >= 4 and key in rest and m.start() > 0:
            out = out[:m.start()] + "." + out[m.end():]
    return out


def read_line_figure(text: str) -> str:
    """The coordinator (29 Dec 2026, 16:51 IST, 3): a how-to-read line never leads ("GST ..., how to read it: Read monthly collections against
    a year earlier ...; November 2026 growth of 27.2% came against ..."); the figure in it does, as a sentence. A line with no figure, and any
    other text, as it is. Pure: tested."""
    first, sep, rest = str(text or "").partition("\n")
    m = _READ_LEAD.match(first)
    if not m:
        return str(text or "")
    body = first[m.end():]
    cut = _cite_at("- " + body) - 2
    said, cite = body[:cut].rstrip(), body[cut:]
    clause = next((c.strip() for c in re.split(r";\s+", said.rstrip(".")) if re.search(r"\d", c)), "")
    if not clause:
        return str(text or "")
    clause = clause[0].upper() + clause[1:]
    return clause + ("" if clause.endswith((".", "!", "?")) else ".") + cite + sep + rest


async def _meaning_vetoed(plain: str, got: Dict[str, Any]) -> bool:
    """The meaning search as a veto (the coordinator, 29 Dec 2026, A): a general question's lead that the older rules took from a Learn FAQ or
    a Learn line, the one shown first, must itself be near the question by meaning (askedas.LEAD_FLOOR), else the honest line stands. Not for
    data cards, economy or sector pages, held figures or dates, a row the asked-as layer took (not called then), or without the model. Never raises."""
    try:
        from . import meaning
        from .askedas import LEAD_FLOOR, _norm as _row_norm, lead_judged, lead_score
        if got.get("rung") != "data" or not meaning.available():
            return False
        from .cards import define_term
        if define_term(plain) is not None:
            return False                              # a Glossary card answers it ("What is the stock split ratio?")
        pieces = got.get("pieces") or []
        lead = pieces[0] if pieces and isinstance(pieces[0], dict) else {}
        said = str(lead.get("text") or "").replace("**", "")
        said = re.sub(r"^\S.{0,200}?\?\s", "", said) if lead.get("kind") == "faq" else said
        if not said or " ".join(said.split())[:60] not in " ".join(str(got.get("text") or "").replace("**", "").split())[:900]:
            return False                              # what is shown first is not this lead (a card or a page took the reply)
        index = meaning._state.get("index")
        indexed = {_row_norm(r[2]).lower() for r in index.rows} if index is not None else set()
        judged = lead_judged(lead, indexed)
        if judged is None:
            return False
        if judged[0] == "text":
            from .askedas import own_page_asked
            if own_page_asked(plain, lead):
                return False
            score = await _meaning_of_pair(plain, judged[1])
            from .askedas import MEANING_SURE, _left_over
            return score is not None and (score < LEAD_FLOOR or (score < MEANING_SURE and _left_over(plain, "", judged[1], judged[1])))
        rows = await meaning.nearest(plain, 150, kinds=["asked_as", "faq"])
        return bool(rows) and lead_score(judged, rows) < LEAD_FLOOR
    except Exception:  # noqa: BLE001
        return False


async def _meaning_of_pair(question: str, row: str) -> Optional[float]:
    """The meaning model's score of a row's own question against the question (unit vectors, so the cosine, on the index's own scale), worked
    out on the search's one thread, its turn released on every path (meaning.turn_call); None when the model is not there or busy."""
    from . import meaning
    try:
        if not meaning.available():
            return None
    except Exception:  # noqa: BLE001
        return None

    def work() -> Optional[float]:
        model, _index = meaning._load(meaning.MODEL_DIR)
        if model is None:
            return None
        with meaning._threads_one():
            return float(model.embed(question) @ model.embed(row))
    return await meaning.turn_call(work, None)


async def _row_last_try(plain: str, question: str) -> str:
    """The asked-as row (words, then the meaning search) with the economy-page and held-row skips lifted, or "" (never raises)."""
    try:
        from .askedas import asked_as, meaning_pick
        row = asked_as(plain, last_try=True)
        if row != plain:
            return row
        from . import meaning
        if not meaning.available():
            return ""
        rows = await meaning.nearest(plain, 8)
        found = meaning_pick(plain, rows, meaning.same_meaning)
        row = asked_as(plain, found, rows, last_try=True) if found else plain
        return row if row != plain else ""
    except Exception:  # noqa: BLE001
        return ""


def glossary_row(row: str) -> str:
    """The Glossary's own "What is <term>?" when the row taken is a Glossary row (the term resolves and no Learn row of that wording answers
    it), else "". Pure over the data files: tested."""
    from . import cards
    r = " ".join(str(row or "").split())
    if not r or not re.match(r"^What (?:is|are) ", r) or row_answer(r):
        return ""
    return r if cards.define_term(r) else ""


async def glossary_taken(question: str) -> str:
    """The Glossary term's question that the asked-as layer, or else the meaning search, takes for the member's wording ("what is an auditor's
    qualified opinion" -> "What is Qualified opinion?", "what is casa ratio in banks" -> "What is CASA ratio?"), or "": what is taken is what is
    served, so the card is looked up for it (the coordinator, 30 Dec 2026, 12:09 IST, point 1). With the explained answers on."""
    if not branch_rules():
        return ""
    from .askedas import asked_as
    plain = depends_plain(doing_plain(latest_plain(question)))
    if asked_as(plain) != plain or row_answer(plain):
        return ""                                 # the words took a row, or #2900's rules reach one: the reply serves it, as before
    row = (await _meaning_row(plain, plain))[1] if not pronoun_unnamed(plain, []) else ""
    taken = glossary_row(row) if row and row != plain else ""
    good = _good_level(plain) if not row or taken else ""      # a Learn row the meaning search took stands ("What should ...")
    if good and not taken and not _meaning_on():
        good = ""                                 # only once the meaning search has looked and found no row: without it a page's FAQ can
                                                  # still answer ("What should a company's debt-to-equity be ...?")
    if good and (not taken or _good_term(good) == _good_term(taken)):
        taken = good                              # the term taken, and that no good level of it is held (point 4)
    return "" if _same_words(taken, question) else taken


_GOOD_ASKED = re.compile(r"^\s{0,3}what (?:is|are) (?:a |an )?(?:good|ideal|healthy|reasonable|normal) (?P<x>[a-z][a-z0-9/&' -]{1,40}?)"
                         r"(?P<y> (?:for|in|of) (?:an? |the )?[a-z][a-z0-9&' -]{1,40}?)?\s{0,2}\??$", re.I)


def _meaning_on() -> bool:
    try:
        from . import meaning
        return bool(meaning.available())
    except Exception:  # noqa: BLE001
        return False


def _good_term(question: str) -> str:
    m = re.match(r"^What is (.{1,80}?)(?: and what level of it counts as good.*)?\?$", str(question or ""))
    return re.sub(r"\s*\([^()]*\)\s*$", "", m.group(1)).lower() if m else ""


def _good_level(question: str) -> str:
    """"what is a good expense ratio for an index fund", no row taking it: the term's meaning, then that no good level is held, asked as
    "What is Expense ratio and what level of it counts as good for an index fund?" (the coordinator, 30 Dec 2026, 12:09 IST, point 4); ""
    when the words name no Glossary term. Pure over the data files: tested."""
    from . import cards
    from .askedas import find
    m = _GOOD_ASKED.match(" ".join(str(question or "").split()))
    if not m or find(question):
        return ""                                 # "what is a good roe": the Learn row asks it word for word and answers it
    t = cards.define_term(f"What is {m.group('x')}?")
    if not t or row_answer(f"What is {m.group('x')}?"):
        return ""
    name = re.sub(r"\s*\([^()]*\)\s*$", "", str(t.get("term") or ""))
    from .answerplan import plan
    full = f"What is {name} and what level of it counts as good{(m.group('y') or '').rstrip()}?"
    return full if plan(full) else f"What is {name} and what level of it counts as good?"   # the concept document's plan must take it


def _same_words(a: str, b: str) -> bool:
    return " ".join(re.findall(r"[a-z0-9]+", str(a or "").lower())) == " ".join(re.findall(r"[a-z0-9]+", str(b or "").lower()))


async def _meaning_row(plain: str, question: str) -> Tuple[str, str]:
    """(question, row): the meaning search's row (askedas.meaning_pick, through asked_as's gates) when word matching took none; else the
    question as it is and no row. Never raises: no meaning search, nothing changes."""
    try:
        from . import meaning
        from .askedas import asked_as, meaning_pick
        if not meaning.available():
            return question, ""
        rows = await meaning.nearest(plain, 8)
        found = meaning_pick(plain, rows, meaning.same_meaning)
        if not found:
            return question, ""
        row = asked_as(plain, found, rows)
        return (row, row) if row != plain else (question, "")
    except Exception:  # noqa: BLE001
        log.warning("ask ladder: the meaning search could not be read; the words stand", exc_info=True)
        return question, ""


_TOOL_SECTION = re.compile(r"›\s(?:What the tool shows|How to read it|How to use it|What it shows|Using the tool)\b")
_TOOL_FAQ = re.compile(r"›\s(?:Common questions|Questions people ask)\s›")   # a tool page's own FAQ answers questions about the thing
_TOOL_ASKED = re.compile(r"\b(?:tool|screen|screener|page|filter|filters|tab|finlit)\b", re.I)


def tool_text_unasked(lines: Sequence[str], question: str) -> List[str]:
    """A tool page's own text ("What the tool shows", "How to read it") never answers a question about the thing it lists ("How are ETFs
    different from mutual funds?"), only a question about the tool (the coordinator, 29 Dec 2026, 19:35 IST). Pure: tested."""
    if _TOOL_ASKED.search(str(question or "")):
        return list(lines)
    return [x for x in lines if not (x.startswith("- ") and "/learn/tools/" in x[_cite_at(x):] and not _TOOL_FAQ.search(x[_cite_at(x):]))]


def nearest_unasked(question: str, got: Dict[str, Any]) -> bool:
    """Whether the reply leads with a nearest Learn row (framed as the closest question) that leaves the asked verb or event unsaid, or asks
    under a condition the question does not (askedas.event_unasked; the coordinator, 29 Dec 2026, 17:01 IST)."""
    pieces = got.get("pieces") or []
    lead = pieces[0] if pieces and isinstance(pieces[0], dict) else {}
    if got.get("rung") == "data" and lead.get("kind") == "formula" and _WHY_MINE.match(" ".join(str(question).split())):
        return True                               # "Why is my fund's NAV lower than my friend's fund?": a rule's text is no reason (19:35 IST)
    if got.get("rung") != "data" or lead.get("kind") != "faq":
        return False
    from .askedas import condition_unasked, event_unasked
    row = str(lead.get("source") or "").split(" › ")[-1]
    if " ".join(row.lower().split()) == " ".join(str(question).lower().split()):
        return False                              # the row asked word for word
    held = row + " " + str(lead.get("text") or "")
    names = [n for n in re.findall(r"\b[A-Z]{2,6}\b", str(question)) if n not in ("IPO", "SIP", "NAV", "ETF", "MF", "FD", "GST", "F&O")]
    names += [n.upper() for n in re.findall(r"\b(?:rbi|sebi|nse|bse|amfi|irdai|pfrda|npci|fed|ecb|imf|fii|dii|fpi)\b", str(question))]
    if any(n.lower() not in held.lower() for n in names):
        return True                               # "How much gold does the RBI have?": a row that never names the RBI is not its answer
    if _DATED_ROW.search(row) and not _DATED_ROW.search(str(question)):
        return True                               # "Can foreigners buy Indian shares?" is not "... in November 2026?"
    if lead.get("framed") == "closest_question":
        return event_unasked(question, row, str(lead.get("text") or ""))
    return condition_unasked(question, row)       # a row found otherwise: only a condition it adds ("... after good results")


_WHY_MINE = re.compile(r"why (?:is|are|was|were|does|do|did|has|have) my\b", re.I)
_DATED_ROW = re.compile(r"\b(?:19|20)\d\d\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\b")


_WHICH_ASKED = re.compile(r"^(?:which|what) (?:countries|nations|states|cities|ports|regions)\b", re.I)   # places: sectors, companies and funds have
                                                                                                        # their own rows and pages
_WHICH_ROW = re.compile(r"^(?:which|who|where|what|name|list)\b", re.I)


def which_kept(lines: Sequence[str], question: str) -> Tuple[List[str], List[str]]:
    """#2900 (the coordinator, 29 Dec 2026, B3): "Which countries does India import oil from?" asks which ones: a Learn line that names no
    list of them and is no FAQ asking "which" never answers it (which_unanswered). (kept lines, dropped lines); the lines as they are for
    any other question. Pure: tested."""
    if not _WHICH_ASKED.match(" ".join(str(question or "").split())):
        return list(lines), []
    out, gone = [], []
    for x in lines:
        if x.startswith("- ") and which_unanswered(question, x[2:_cite_at(x)].strip()):
            gone.append(x)
        else:
            out.append(x)
    return out, gone


_LEAD_FRAGMENT = re.compile(r"^(?i:most|much|some|all|none|little|part|half|nearly all|almost all|about half) of (?:it|them)\. (?=[A-Z₹$0-9])")
_NAMES_LISTED = re.compile(r"\b[A-Z][a-z]{2,20}(?: [A-Z][a-z]{2,20})?(?:, [A-Z][a-z]{2,20}(?: [A-Z][a-z]{2,20})?){1,12},? and (?:the )?[A-Z][A-Za-z]{1,20}")


def which_unanswered(question: str, lead_text: str) -> bool:
    """#2900 (B3): a "Which countries ...?" question whose lead names no list of them ("A, B and C") and asks no "which" of its own is not
    answered: FinLit doesn't hold it. False for any other question. Pure: tested."""
    if not _WHICH_ASKED.match(" ".join(str(question or "").split())):
        return False
    t = str(lead_text or "")
    own = faq_question_of("- " + t) if t.startswith("**") else ""
    return not (own and _WHICH_ROW.match(own)) and not _NAMES_LISTED.search(t)


def no_fragment_lead(text: str) -> str:
    """#2900 (B3): a line one opening on a fragment that answers a "how much" row's own wording ("Most of it. India imported ...") opens on
    the full sentence after it. Any other text as it is. Pure: tested."""
    first, sep, rest = str(text or "").partition("\n")
    m = _LEAD_FRAGMENT.match(first)
    return first[m.end():] + sep + rest if m else str(text or "")


_LATEST_ASKED = re.compile(r"^what (?:did|was|were|has|have) (india(?:'s|\u2019s) |the )?([a-z][a-z ]{2,30}?) (?:do |done |been |doing )?"
                           r"(?:last month|in the last month|this month|lately|recently|of late)\?$")
_HEADLINE = frozenset(("inflation", "cpi inflation", "wpi inflation", "retail inflation", "food inflation", "core inflation", "gdp growth",
                       "growth", "gdp", "unemployment", "the unemployment rate", "unemployment rate", "repo rate", "iip", "industrial output",
                       "fiscal deficit", "trade deficit", "gst collection", "gst collections", "the repo rate"))


_DOING_ASKED = re.compile(r"^how (?:has|have) (?:the )?([a-z][a-z &-]{1,40}?) (sector|industry|sub-industry|stocks|shares|companies) "
                          r"(?:performed|done|fared|been doing|gone)(?: (?:lately|recently|of late|in recent months|these days))?\?$")


def doing_plain(question: str) -> str:
    """#2900 (the coordinator, 29 Dec 2026, B5): "How has the cement sector performed lately?" is "How is the cement sector doing?"
    (done, performed, fared; lately, recently): that wording is searched, and no period is asked back. Any other question as it is.
    Pure: tested."""
    q = " ".join(str(question or "").split())
    m = _DOING_ASKED.match(q.lower())
    if not m:
        return str(question or "")
    return f"How is the {q[m.start(1):m.end(1)]} {m.group(2)} doing?"


_FIRST_MEANING = re.compile(r"^\s{0,3}(what (?:is|are) (?:an? |the )?[A-Za-z][A-Za-z0-9/&().-]{0,30}(?: [A-Za-z0-9/&().-]{1,30}){0,4}?),?"
                            r" and ((?:who|when|where|can|is|are|does|do|what level|how (?:does|do|can|is|are|much))\b[^?]{2,100}?)\s{0,2}\??$", re.I)
_OF_IT = re.compile(r"\b(?:it|its|they|them|their)\b|\bone$", re.I)        # "how do I open one": the same thing (point B)


def meaning_first(question: str) -> Optional[Tuple[str, str]]:
    """("What is <X>?", the later part) for a question whose first part asks a meaning and whose later part asks something more of it
    ("what is a recession and how does it affect stocks", "who can buy it"); None otherwise: a "why" or "what" part (second_part and
    part_not_held answer those), a part of another thing or a judgement ("how big should it be"). With the explained answers on
    (branch_rules). Pure: tested."""
    if not branch_rules():
        return None
    m = _FIRST_MEANING.match(" ".join(str(question or "").split()))
    if not m or re.search(r"\b(?:and|or|vs|versus|between)\b", m.group(1), re.I) or not _OF_IT.search(m.group(2)) \
            or re.search(r"\bshould\b", m.group(2), re.I):
        return None                                       # the later part asks of the same thing ("who can buy it"), never a judgement
    return m.group(1)[:1].upper() + m.group(1)[1:] + "?", m.group(2)


_BACK_PART = re.compile(r"^(.{5,160}?),? and (?:is|are|was|were|does|do|can|should|will) (?:it|they|this|these|that)\b[^?]{0,80}\?$", re.I)


def subject_part(question: str) -> str:
    """#2900 (B7): "What is short selling and is it allowed?": the second part only asks back about the first one's subject ("it"), so the
    topic is the first part's ("What is short selling?"). Any other question as it is. Pure: tested."""
    q = " ".join(str(question or "").split())
    m = _BACK_PART.match(q)
    return m.group(1).rstrip(" ,") + "?" if m else str(question or "")


def latest_plain(question: str) -> str:
    """#2900 (the coordinator, 29 Dec 2026, B2): a headline measure asked for last month or lately ("What did inflation do last month?",
    "What was inflation last month?") asks its newest held figure, as "What is inflation now?" does: that wording is searched. Only for the
    fixed measures in _HEADLINE; any other question as it is. Pure: tested."""
    q = " ".join(str(question or "").split())
    m = _LATEST_ASKED.match(q.lower())
    if not m or m.group(2).strip() not in _HEADLINE:
        return str(question or "")
    head = "India's " if (m.group(1) or "").startswith("india") else "the " if m.group(1) else ""
    return f"What is {head}{q[m.start(2):m.end(2)].strip()} now?"        # the asker's own letters: "GDP" stays "GDP"


_UNHELD_ASKING = re.compile(r"^FinLit doesn't hold (?:an answer on |an explanation of |a text on )?(?:what happens|what|why|how|when|where|whether)\b"
                            r"|^FinLit doesn't hold an explanation of the [^.\n]{1,120}?\b(?:to|for) [a-z]")


def plain_unheld(text: str) -> str:
    """#2900 (the coordinator, 29 Dec 2026, point 6): a "not held" line one that quotes the asking back ("FinLit doesn't hold what happens to
    ...", "... why share prices fall ...", "... an explanation of the minimum amount to invest ...") reads "FinLit doesn't hold an answer to
    this question." Any other text: as it is. Pure: tested."""
    first, sep, rest = str(text or "").partition("\n")
    if _UNHELD_ASKING.match(first.strip()):
        return "FinLit doesn't hold an answer to this question." + sep + rest
    return str(text or "")


LINE_ONE_WORDS = 45                 # the coordinator (28 Dec 2026, run 7 A, 2b): line one's cap, its citation left out
LINE_ONE_FRAGMENT = 4      # a first sentence of fewer words ("Very.", "Yes, mostly.") is a fragment: it goes with the next one


_CITE_SPAN = re.compile(r"\s?\((?:FinLit (?:Learn|Glossary)|close,|finlitventures\.com)[^()]{0,400}(?:\([^()]{0,80}\)[^()]{0,200})*\)")


def _words_of(text: str) -> int:
    """Words a member reads as the answer: every citation left out, wherever it stands in the line."""
    return len(re.findall(r"\S+", _CITE_SPAN.sub("", text or "")))


def cap_line_one(text: str) -> str:
    """Line one within LINE_ONE_WORDS words, its citation left out (the coordinator, 28 Dec 2026, run 7 A: no grader change; the cap rule):
    it ends at the last whole sentence that keeps it within the cap, its citation after it, and the sentences cut follow as the next
    paragraph, word for word (nothing held is lost). A first sentence over the cap alone is left as it is (named for AI-CONTENT to reword).
    Pure: tested."""
    lines = (text or "").split("\n")
    at = next((i for i, x in enumerate(lines) if x.strip()), None)
    if at is None:
        return text
    line = lines[at]
    bullet = "- " if line.startswith("- ") else ""
    body = line[len(bullet):]
    cut = _cite_at(body) if "(FinLit " in body else len(body)
    said, cite = body[:cut].rstrip(), body[cut:].strip()
    if _words_of(said) <= LINE_ONE_WORDS:
        return text
    parts = [x for x in sentences(said, "A-Z₹\"(", ".!?") if x]
    while len(parts) >= 2 and _words_of(parts[0]) < LINE_ONE_FRAGMENT:
        parts = [f"{parts[0]} {parts[1]}"] + parts[2:]          # run 8 (M6-1): "Very." is never line one alone; it joins the next sentence
    if len(parts) < 2 or _words_of(parts[0]) > LINE_ONE_WORDS:
        return text
    keep: List[str] = []
    for x in parts:
        if _words_of(" ".join(keep + [x])) > LINE_ONE_WORDS:
            break
        keep.append(x)
    rest = " ".join(parts[len(keep):])
    head = f"{bullet}{' '.join(keep)}" + (f" {cite}" if cite else "")
    return "\n".join(lines[:at] + [head, "", rest] + lines[at + 1:])


def _no_heading_lead(text: str) -> str:
    """Line one is never a heading that ends in ":" over the points that hold the figures (the coordinator, 28 Dec 2026, MKT-21: "From FinLit's
    index prices (...); they describe the latest levels, not where they go next:" stood where India VIX's 14.77 belongs). With a figure in
    the first point under it, that point opens the reply and the heading follows it, as the scope line it is, ending in a full stop; nothing
    is taken out. Pure: tested."""
    lines = (text or "").split("\n")
    at = next((i for i, x in enumerate(lines) if x.strip()), None)
    if at is None or not lines[at].rstrip().endswith(":"):
        return text
    nxt = next((i for i in range(at + 1, len(lines)) if lines[i].strip()), None)
    if nxt is None or nxt != at + 1 or not lines[nxt].startswith("- ") or not re.search(r"\d", lines[nxt]):
        return text
    # run 8 (MKT-21): the index heading comes as a point itself ("- From FinLit's index prices ...:"); its dash goes with the colon
    head = re.sub(r"^- ", "", lines[at].rstrip()[:-1].rstrip()) + "."
    return "\n".join(lines[:at] + [lines[nxt][2:], "", head] + lines[nxt + 1:])


def _no_bold_lead(text: str, question: str = "") -> str:
    """Line one never opens with ANOTHER question in bold (the coordinator, 28 Dec 2026: ECO-07 asked last month's CPI and opened on "**Why
    did inflation cross 6% in October 2026?**", MFD-24 on a rebalancing FAQ): it reads answer first, then which question that answer is
    written for, in faqlead's own frame, then its cite. A FAQ that answers the question asked (faqlead.straight) keeps its bold question:
    that is the straight answer's own form. The rest of the reply is unchanged. Pure: tested."""
    lines = (text or "").split("\n")
    at = next((i for i, x in enumerate(lines) if x.strip()), None)
    if at is None:
        return text
    m = re.match(r"(- )?\*\*([^*\n]{3,300}?\?)\*\*\s+(\S.*)$", lines[at])
    if not m or (question and _faqlead_straight(question, m.group(2), m.group(3))):
        return text
    body = m.group(3)
    cut = _cite_at(body)
    said, cite = body[:cut].rstrip(), body[cut:]
    if not said:
        return text
    said = said if said.endswith((".", "?", "!", "…")) else said + "."
    lines[at] = f"{m.group(1) or ''}{said} {CLOSEST_QUESTION.format(ask=m.group(2))}{cite}"
    return "\n".join(lines)


def _no_dash(text: str) -> str:
    """Line one is an answer, never a list point (the coordinator's ruling, 27 Dec 2026, 19:18: no leading "- " with the explained answers on;
    the rest of the reply is unchanged, and a FAQ's question that leads stays). Pure: tested."""
    lines = (text or "").split("\n")
    at = next((i for i, x in enumerate(lines) if x.strip()), None)
    if at is not None and lines[at].startswith("- "):
        lines[at] = lines[at][2:]
    return "\n".join(lines)



def own_row_reply(question: str, said: str = "") -> Optional[Dict[str, Any]]:
    """#2900 (the coordinator, 28 Dec 2026): a reply about to say "not held" for a question the Learn pack has its own row for (pack_answer:
    a judged ratio's FAQ, a difference's two rows, the ELSS lock-in, the record date) is that row instead, shaped as every Learn answer is.
    None when the pack holds no row. Never raises."""
    from . import explain
    from .answergeneral import RANKING, asked_words_held, asked_words_of
    try:
        shaped_row = bool(row_answer(question))
        ranked = RANKING.search(question or "") or re.search(r"\b(?:which|what)\b[^?]{0,60}?\b(?:fastest|slowest|quickest)\b", question or "", re.I)
        lines = pack_answer(question)
        lines = count_needed(figure_needed(sentence_leads(lines), question), question) if lines else lines
        lines = second_part(lines, question) if lines else lines          # both parts asked: both answered, or the second named (point 5)
        lines = direction_agrees(lines, question) if lines else lines     # hurt / helps agree (30 Dec 2026, point 4)
        lines = which_kept(lines, question)[0] if lines else lines        # "Which countries ...?": a row naming none is no answer (B3)
        facts = [x for x in lines if x.startswith("- ")]
        if not facts:
            return None
        plain = period_plain(question)
        n = len(asked_words_of(plain))
        own = asked_words_held(plain, faq_question_of(facts[0]) or "") >= n > 0
        first = str(said or "").strip().split("\n", 1)[0]
        term = first.split(":", 1)[0] if ":" in first[:120] and not first.startswith("FinLit doesn't hold") else ""
        meant = bool(term) and asked_words_held(plain, term) >= n > 0       # a meaning given of the very term asked stands
        if not shaped_row and (ranked or meant or not (own or str(said or "").startswith("FinLit doesn't hold"))):
            return None                           # a ranking has its own rule; a meaning already given stands, but for the question's own row
        pair = len(facts) == 2 and bool(_DIFF_ASKED.search(question or ""))      # a difference: both sides' meanings side by side
        shaped = None if pair else explain.compose(question, lines)
        if pair:                                      # side by side, each its meaning alone: no FAQ question framed between them
            facts = [re.sub(r"^- \*\*[^*]{1,300}\*\*\s", "- ", x) for x in facts]
        text = "\n".join(facts) if pair else ("\n".join(shaped["lines"]).strip() if shaped else _no_dash("\n".join(facts)))
        text = drop_asked(question, text)
        calls = [("search_documents", {"query": question[:200]})]
        return {"rung": "data", "text": text, "calls": calls, "tools": ["search_documents"], "pages": learn_pages(lines),
                **({"parts": _drop_in_parts(question, shaped["parts"]), "followups": shaped["followups"]} if shaped else {}),
                **({"pieces": shaped["pieces"]} if shaped and shaped.get("pieces") else {})}
    except Exception:  # noqa: BLE001
        log.warning("ask ladder: the question's own Learn row could not be shown", exc_info=True)
        return None


async def _no_model(gw: Any, question: str, *, named: Sequence[str] = (), symbol: Optional[str] = None,
                    reads: Sequence[Tuple[str, Dict[str, Any], Any]] = (), intro: str = DATA_INTRO, seconds: float = FALLBACK_SECONDS,
                    read_more: bool = True) -> Dict[str, Any]:
    """Rungs 3 and 4: an answer without any model. {"text", "rung" ("data" | "have"), "calls", "tools", "pages"}. Never raises, never empty.
    A general question the rungs did not answer (the honest reply, or Learn lines from other pages) is explained from its one Learn page and
    the Glossary (ask/general.py, OWN-AI, 26 Dec 2026), behind ASK_EXPLAIN, for a question naming no company."""
    from . import explain, general
    who = [x for x in [*named, *([symbol] if symbol else [])] if x]
    if pronoun_unnamed(question, who):   # either switch: "which one do you mean?" was never behind ASK_EXPLAIN (the coordinator, 29 Dec, 19:10 IST)
        return {"rung": "clarify", "text": WHICH_COMPANY, "calls": [], "tools": [], "pages": [{"to": "/screener", "label": "Find it on FinLit"}]}
    if explain.on() and len(set(who)) == 1 and hasattr(gw, "json"):
        # one company's held items (its rating, people, legal matters, meetings, dates, corporate actions, insider trades, news): from what
        # FinLit holds, before the rungs (ask/held.py, OWN-AI, 27 Dec 2026); None leaves the rungs to answer as before
        from . import held
        got = await held.answer(gw, question, str(who[0]).upper())
        if got:
            return got
    res = await _rungs(gw, question, named=named, symbol=symbol, reads=reads, intro=intro, seconds=seconds, read_more=read_more)
    until = time.monotonic() + general.SECONDS
    if who or not explain.on():
        return res
    got = await general.instead(gw, question, res, until)
    if branch_rules() and got.get("rung") == "have":
        own = own_row_reply(question, str(got.get("text") or ""))   # #2900: the question's own Learn row answers before "not held" is said
        if own is not None:
            return own
    return got


async def _rungs(gw: Any, question: str, *, named: Sequence[str] = (), symbol: Optional[str] = None,
                 reads: Sequence[Tuple[str, Dict[str, Any], Any]] = (), intro: str = DATA_INTRO, seconds: float = FALLBACK_SECONDS,
                 read_more: bool = True) -> Dict[str, Any]:
    until = time.monotonic() + seconds
    from . import explain as _explain
    _RULES.set(_explain.on())                      # the one switch check (the coordinator's ruling, 28 Dec 2026): every rule reads branch_rules()
    who = [x for x in [*named, *([symbol] if symbol else [])] if x]
    hidden: Optional[Dict[str, Any]] = None       # OWN-AI: the data answer the on-topic guard held back (its score and Learn links)
    read_failed = False
    try:
        if card_hook is not None:                  # B3: the answer cards, when they are in
            try:
                got = await asyncio.wait_for(card_hook(gw, question, symbol, list(reads)), timeout=max(0.5, until - time.monotonic()))
            except Exception:
                log.warning("ask ladder: the answer card could not be made", exc_info=True)
                got = None
            if isinstance(got, dict) and str(got.get("text") or "").strip():
                return {"rung": "data", "text": str(got["text"]).strip(), "calls": list(got.get("calls") or []), "tools": list(got.get("tools") or []),
                        "pages": list(got.get("pages") or [])}
        own = await _own_answer(gw, question, until)    # task #814 part 2 (F6): our own writer's kept answer to this very question
        if own is not None:
            return {"rung": "own", "text": own["text"], "calls": [], "tools": [], "pages": [], "asOf": own.get("asOf")}
        if one_unnamed(question, who):
            raise _Unnamed()
        sym0 = list(dict.fromkeys(str(x) for x in who if x))
        if len(sym0) == 1:                         # B7, the hand-off (the coordinator's ruling, 26 Dec 2026): switch on, one company named, no
            from .companyexplain import default_card, owns  # card took it: the explainer owns it; what the ladder would gather never opens it
            if owns(question):
                try:
                    got = await asyncio.wait_for(default_card(gw, question, sym0[0], own=True), timeout=max(0.5, until - time.monotonic()))
                except Exception:
                    log.warning("ask ladder: the company explainer could not be made; the ladder answers", exc_info=True)
                    got = None
                if isinstance(got, dict) and str(got.get("text") or "").strip():
                    return {"rung": "data", "text": str(got["text"]).strip(), "calls": list(got.get("calls") or []),
                            "tools": [n for n, _ in got.get("calls") or []], "pages": list(got.get("pages") or []),
                            "level": got.get("level") or "standard", **({"parts": got["parts"]} if got.get("parts") else {}),
                            **({"followups": list(got["followups"])} if got.get("followups") else {})}
        lines, used = facts_of(reads, question)
        quick = False
        if not lines and read_more and gw is not None:
            more = await _quick_reads(gw, question, who, until)
            lines, used = facts_of(more, question)
            quick = True
        lines = describe_only(lines)
        lines, used = off_topic_search(lines, used, more if quick else reads, question, " ".join(who))
        searched = list(lines)                     # the reply's own lines before the lead rules: what they hold is read first (held_answer)
        held_kept = False                          # held_answer's lines hold the asked subject in its own words: the topic guard is not theirs
        company_line = next((x for x in lines if x.startswith("- ")), "")
        company_led = not who and await company_faq_lead(gw, lines, question, until)
        meant = bool(meaning_asked(question))     # a question for a meaning is never asked back (the coordinator, 28 Dec 2026)
        thing = company_thing_asked(question)      # only a thing a company has is asked back; a commodity, a sector, a rule never
        if company_led and not meant and thing:    # another company's FAQ: ask which company, never answer with it
            return {"rung": "clarify", "text": WHICH_COMPANY, "calls": [], "tools": [], "pages": [{"to": "/screener", "label": "Find it on FinLit"}]}
        place_gap = None
        rules, own = main_rules(), branch_rules()   # main's rules, and #2900's and #2923's (never ask_explain_company alone); the coordinator's ruling (28 Dec 2026, #2873): with the explained answers off the reply is
        if not rules:                              # main's, but for the question's own FAQ leading; every lead, gate, swap or drop rule of
            lines = own_faq_leads(lines, question)  # this branch runs only with them on. The one switch check.
        elif not own:                              # ask_explain_company alone: main's rules exactly as on main, none of #2900's or #2923's
            named_as = " ".join(who)
            if who and gw is not None:                 # the named companies' own names: a company is never the question's particular subject
                try:
                    from .companies import names_of
                    named_as += " " + " ".join(n for _, n in (await names_of(gw, who)).values())
                except Exception:
                    log.warning("ask ladder: the named companies' names could not be read", exc_info=True)
            lines, not_asked = asked_learn_lines(lines, used, question, named_as)
            lines, off_lead = particular_lead(lines, used, question, named_as)     # the lead must name the subject asked about
            lines, no_attr = attribute_unheld(lines, used, question)               # an asked tax, fee, lock-in ... that no line speaks of
            lines, terms = sector_terms_lead(lines, used, question, named_as)     # a sector's glossary block leads only its own sector's question
            not_asked = not_asked + off_lead + no_attr + terms
            before_faq = list(lines)
            lines, faq_off = faq_lead_lines(lines, question)                     # the one FAQ-lead rule: straight, the closest question, or off
            first_faq = next((x for x in before_faq if faq_question_of(x)), None)
            if first_faq is not None and first_faq in faq_off:                   # the leading FAQ was off the subject: no answer of something else
                lines, off_subject = on_subject_lines(lines, question)
                faq_off = faq_off + off_subject
            not_asked = not_asked + faq_off
            if not who:                                                           # a company's line never leads a question naming none (NEW-14)
                lines, company_lines = await company_line_lead(gw, lines, question, until)
                lines, off_lead_lines = subject_lead(lines, question)              # nor a Learn line off the subject (CUR-08, CBK-14)
                lines, off_head = head_lead(lines, question)                        # the asked head noun leads (run 7 B: yield, switch, KYC ...)
                lines, off_measure = measure_lead(lines, question)                  # the asked verb or measure leads (#2873 review, point 3)
                off_head = off_head + off_measure
                lines = newest_year_leads(lines, question)                          # the newest held year leads (FIS-07)
                lines = answering_sentence_leads(lines, question)                   # the sentence that answers leads its line (run 8, FIS-07)
                not_asked = not_asked + company_lines + off_lead_lines + off_head
            lines = clause_answers(lines, question)
            better = held_over(lines, searched, question)
            if better:                                 # a held answer never stands behind a line that holds less of what was asked (point A)
                lines, held_kept = better, True
            lines = level_now_leads(lines, searched, question)                       # "What is X now?": the newest held level leads (F)
            lines = count_not_lead(lines, question)                                  # "What is X?" never leads with how many X (E)
            lines, off_subject = subject_gate(lines, question) if _guard_on() else (lines, [])   # (D), behind the guard's switch
            not_asked = not_asked + off_subject
            if company_led and meant:                  # the meaning asked, never that company's FAQ: the Glossary's meaning and formula lead
                lines, held_kept = meaning_formula_leads(lines, question, company_line), True
            elif company_led and not thing:            # "How are silver prices doing?": that company's lines go (#2873)
                lines = [x for x in lines if x != company_line]
            if not_asked and not any(x.startswith("- ") for x in lines):
                kept = (held_answer(searched, question) or pack_answer(question)) if not not_kept(question) else []
                kept = subject_gate(kept, question)[0] if kept and _guard_on() else kept
                if kept:                               # (a series FinLit does not keep is said so, never a line that names its words)                               # the coordinator (28 Dec 2026, #2873 review, point 2): a held answer is never replaced
                    lines, not_asked, held_kept = kept, [], True
            if not_asked and not any(x.startswith("- ") for x in lines):
                if len(set(who)) == 1 and gw is not None:  # a company's own figures answer what its statements hold (COM-15: its debt), never "not held"
                    from .valuecards import value_card
                    try:
                        got = await asyncio.wait_for(value_card(gw, question, str(who[0])), timeout=max(0.5, until - time.monotonic()))
                    except Exception:
                        log.warning("ask ladder: the company's own figures could not be read", exc_info=True)
                        got = None
                    if isinstance(got, dict) and str(got.get("text") or "").strip():
                        return {"rung": "data", "text": str(got["text"]).strip(), "calls": list(got.get("calls") or []),
                                "tools": list(got.get("tools") or []), "pages": list(got.get("pages") or [])}
                hidden = {"score": 0.0, "pages": learn_pages(not_asked), "gap": unheld(question, not_asked)}   # nothing on what was asked: the honest reply
                raise _Unnamed()
        else:
            named_as = " ".join(who)
            if who and gw is not None:                 # the named companies' own names: a company is never the question's particular subject
                try:
                    from .companies import names_of
                    named_as += " " + " ".join(n for _, n in (await names_of(gw, who)).values())
                except Exception:
                    log.warning("ask ladder: the named companies' names could not be read", exc_info=True)
            lines, not_asked = asked_learn_lines(lines, used, question, named_as)
            lines, off_lead = particular_lead(lines, used, question, named_as)     # the lead must name the subject asked about
            lines, no_attr = attribute_unheld(lines, used, question)               # an asked tax, fee, lock-in ... that no line speaks of
            lines, terms = sector_terms_lead(lines, used, question, named_as)     # a sector's glossary block leads only its own sector's question
            not_asked = not_asked + off_lead + no_attr + terms
            before_faq = list(lines)
            lines, faq_off = faq_lead_lines(lines, question)                     # the one FAQ-lead rule: straight, the closest question, or off
            first_faq = next((x for x in before_faq if faq_question_of(x)), None)
            if first_faq is not None and first_faq in faq_off:                   # the leading FAQ was off the subject: no answer of something else
                lines, off_subject = on_subject_lines(lines, question)
                faq_off = faq_off + off_subject
            not_asked = not_asked + faq_off
            if not who:                                                           # a company's line never leads a question naming none (NEW-14)
                lines, company_lines = await company_line_lead(gw, lines, question, until)
                lines, off_lead_lines = subject_lead(lines, question)              # nor a Learn line off the subject (CUR-08, CBK-14)
                lines, off_head = head_lead(lines, question)                        # the asked head noun leads (run 7 B: yield, switch, KYC ...)
                lines, off_measure = measure_lead(lines, question)                  # the asked verb or measure leads (#2873 review, point 3)
                off_head = off_head + off_measure
                lines = newest_year_leads(lines, question)                          # the newest held year leads (FIS-07)
                lines = answering_sentence_leads(lines, question)                   # the sentence that answers leads its line (run 8, FIS-07)
                lines = share_lead(lines, question)                                 # a share asked and not held is said first (M6-13)
                lines = degree_lead(lines, question)                                # "Very." reads "Very concentrated: ..." (M6-1)
                not_asked = not_asked + company_lines + off_lead_lines + off_head
            lines = clause_answers(lines, question)
            better = held_over(lines, searched, question)
            if better:                                 # a held answer never stands behind a line that holds less of what was asked (point A)
                lines, held_kept = better, True
            leveled = level_now_leads(lines, searched, question)                     # "What is X now?": the newest held level leads (F)
            no_level, lines = leveled == list(lines), leveled
            lines = count_not_lead(lines, question)                                  # "What is X?" never leads with how many X (E)
            lines, off_subject = subject_gate(lines, question) if _guard_on() else (lines, [])   # (D), behind the guard's switch
            lines = no_bare_header(after_failed_read(no_note_lead(x_on_y_gate(lines, question), question)))
            lines = direction_agrees(lines, question)                                # hurt / helps must agree (30 Dec 2026, point 4)
            if branch_rules():
                lines = no_bare_header(tool_text_unasked(lines, question))
            equal = meaning_in_context_leads(formula_leads(equal_faq_leads(lines, question), question), question)   # a listed equal (#2900);
            if equal != list(lines):                                                 # it holds the subject in the FAQ's words: the topic
                lines, held_kept = equal, True                                       # guard is not its
            elif no_level and not who and page_lead_line(question):                # what a Learn page is about: its own first sentence (#2900 l)
                newest = level_now_leads(lines, searched, question.rstrip(" ?") + " now?")   # a newer held level of it still leads
                paged = newest if newest != list(lines) else page_leads(lines, question)
                lines, held_kept = paged, held_kept or paged != list(lines)
            lines = [_COUNT_WORD.sub(r"\1", x) if x.startswith("- ") else x for x in lines]   # "Services: 7 answers: ..." (#2900 n)
            dated = next_date_leads(lines, question)                                 # the next date leads; a passed item never shows (o)
            held_kept = held_kept or (dated != list(lines) and bool(next_page_line(question)))
            lines = dated
            lines = figure_needed(sentence_leads(lines), question)                   # a sentence leads; a rate asked is a figure (p, q)
            lines = count_needed(lines, question) if not who else lines             # a count asked is a count of that thing (n)
            lines = whole_needed(lines, question)                                   # a part's figure never stands for the whole (n1)
            per_head = _PER_HEAD_ASKED.search(question or "")
            if (_WHOLE_ASKED.match(question or "") and not any(x.startswith("- ") for x in lines)) or \
                    (per_head and not any(re.search(r"\bper (?:capita|head|person)\b", x, re.I) for x in lines if x.startswith("- "))):
                gdp = page_lead_line("What is India's GDP?")                        # the honest line, the GDP page linked under it
                if gdp:
                    gap_said = (f"FinLit doesn't hold India's {per_head.group(1) if per_head.group(1).isupper() else per_head.group(1).lower()} per {per_head.group(2).lower()}." if per_head
                                else "FinLit doesn't hold the size of India's economy.")
                    place_gap, lines, held_kept, not_asked = gap_said, ["From FinLit Learn:", gdp], True, []
            lines = asked_clause_first(lines, question)                             # the reserves asked come before the rupee (p)
            lines = other_term_off(lines, question)                                 # a meaning asked: another term's meaning goes (d)
            lines = own_sector_only(lines, question) if not who else lines         # a sector's biggest come from its own page (b)
            lines, never = never_leads(lines, question)                             # a chart reading or a fragment never leads (point 3)
            not_asked = not_asked + never
            desk = [x for x in lines if x.startswith("- FinLit doesn't hold ") and x[len("- FinLit doesn't hold "):].startswith(DESK_UNHELD)]
            if desk and any(x.startswith("- ") and x not in desk for x in lines):     # the desk closed: its "not held" never stands over a
                lines = [x for x in lines if x not in desk]                           # held Learn line (#2900, 29 Dec, point 4)
            largest = sector_largest_line(question) if not who else None
            if largest:                                # the sector page's own table by market value, unless its own FAQ on its largest leads
                first = next((x for x in lines if x.startswith("- ")), "")
                own_faq = _learn_page_of(first) == _learn_page_of(largest) and re.search(r"\b(?:largest|biggest)\b", faq_question_of(first) or "", re.I)
                if not own_faq:
                    lines = ["From FinLit Learn:", largest] + [x for x in lines if x.startswith("- ") and _learn_page_of(x) == _learn_page_of(largest)]
                    held_kept, not_asked = True, []
            a_place = bool(_PLACE_RX.search(question or "") and _ECONOMY_ASKED.search(question or "")   # "Tamil Nadu's GDP" names no company (TNPL);
                           and re.search(r"(?:'s|\u2019s)\s|\bin\s[A-Z]", question or "")                    # "Kerala Ayurveda share price" does
                           and not re.search(r"\b(?:shares?|stocks?|ltd|limited|company|ipo)\b", question or "", re.I))
            placed = place_lines(question, lines, searched) if not who or a_place else None      # a state's economy: not held, India's after it
            if placed is not None:
                place_gap, lines, held_kept, not_asked = placed[0], placed[1], True, []
            metal = (silver_lines(question) or moved_lines(lines, question)) if not who and placed is None else None
            if metal is not None:                      # silver's newest held move, named, or "doesn't hold a silver price" (#2900)
                gap_line, lines = metal
                if gap_line:
                    place_gap = gap_line
                held_kept, not_asked = True, []
            row = row_answer(question) if not who and placed is None and metal is None else []
            if row and all(diff_sides(question)):      # a difference: both sides' rows side by side, as own_row_reply gives them
                paired = own_row_reply(question)
                if paired is not None:
                    return paired
            if row:                                    # a shaped question reaches its own row (or the two sides' meanings) first (#2900 c);
                page = _learn_page_of(next((x for x in row if x.startswith("- ")), ""))     # its own page's other lines stay after it (f)
                lines = row + [x for x in lines if x.startswith("- ") and page and _learn_page_of(x) == page and x not in row]
                held_kept, not_asked = True, []
            lines = second_part(lines, question) if not who else lines             # both parts asked: both answered, or the second named
            not_asked = not_asked + off_subject
            if company_led and meant:                  # the meaning asked, never that company's FAQ: the Glossary's meaning and formula lead
                lines, held_kept = meaning_formula_leads(lines, question, company_line), True
            elif company_led and not thing:            # "How are silver prices doing?": that company's lines go (#2873)
                lines = [x for x in lines if x != company_line]
            if not any(x.startswith("- ") for x in lines) and (not_asked or (not who and pack_answer(question))):
                kept = (held_answer(searched, question) or pack_answer(question)) if not not_kept(question) else []
                kept = subject_gate(kept, question)[0] if kept and _guard_on() else kept
                kept = figure_needed(sentence_leads(kept), question) if kept else kept   # a sentence; a rate asked is a figure, here too (#2900)
                kept = people_needed(count_needed(kept, question), question) if kept and not who else kept
                kept = own_sector_only(kept, question) if kept and not who else kept
                kept = second_part(kept, question) if kept and not who else kept   # both parts asked, here too
                kept = direction_agrees(kept, question) if kept else kept          # hurt / helps agree, here too (point 4)
                if kept:                               # (a series FinLit does not keep is said so, never a line that names its words)                               # the coordinator (28 Dec 2026, #2873 review, point 2): a held answer is never replaced
                    lines, not_asked, held_kept = kept, [], True
            if not_asked and not any(x.startswith("- ") for x in lines):
                if len(set(who)) == 1 and gw is not None:  # a company's own figures answer what its statements hold (COM-15: its debt), never "not held"
                    from .valuecards import value_card
                    try:
                        got = await asyncio.wait_for(value_card(gw, question, str(who[0])), timeout=max(0.5, until - time.monotonic()))
                    except Exception:
                        log.warning("ask ladder: the company's own figures could not be read", exc_info=True)
                        got = None
                    if isinstance(got, dict) and str(got.get("text") or "").strip():
                        return {"rung": "data", "text": str(got["text"]).strip(), "calls": list(got.get("calls") or []),
                                "tools": list(got.get("tools") or []), "pages": list(got.get("pages") or [])}
                hidden = {"score": 0.0, "pages": learn_pages(not_asked), "gap": unheld(question, not_asked)}   # nothing on what was asked: the honest reply
                raise _Unnamed()
            if not who and not held_kept:          # B8: "How many people invest in mutual funds?" asks a count of people: a line counting
                counted = people_needed(count_needed(lines, question), question)   # none (overseas limits) is another subject's: never leads
                if not any(x.startswith("- ") for x in counted) and any(x.startswith("- ") for x in lines):
                    hidden = {"score": 0.0, "pages": learn_pages(lines), "gap": unheld(question, lines)}
                    raise _Unnamed()
                lines = counted
            if not who:                            # "Which countries ...?" asks which: a row answering how much or why is another question's
                lines, gone_w = which_kept(lines, question)          # (#2900, 29 Dec, B3: "How much of India's oil does the country import?")
                if gone_w and not any(x.startswith("- ") for x in lines):
                    hidden = {"score": 0.0, "pages": learn_pages(gone_w), "gap": unheld(question, gone_w)}
                    raise _Unnamed()
            if not who and not company_led:        # a line found after the first check (a held row, the pack's) is held to the same rule: a
                gone = []                          # company's FAQ never leads a question that names no company (#2900, 29 Dec: Hindustan Zinc's
                while any(x.startswith("- ") for x in lines) and await company_faq_lead(gw, lines, question, until):   # P/E for "Does a high
                    lead = next(x for x in lines if x.startswith("- "))                    # dividend yield mean a good stock?")
                    gone.append(lead)
                    lines = [x for x in lines if x != lead]
                if gone and not any(x.startswith("- ") for x in lines):
                    hidden = {"score": 0.0, "pages": learn_pages(gone), "gap": unheld(question, gone)}
                    raise _Unnamed()
        if own:                                    # #2900 n, o: never a page's count of its answers, never an item marked passed
            lines = [y for y in ((no_heading_run(no_passed(_COUNT_WORD.sub(r"\1", x))) if x.startswith("- ") else x) for x in lines) if y]
        sym1 = _bare_card(lines, more if quick else reads, who)
        if sym1:                                   # B7 (the coordinator's ruling, 25 Dec 2026): the one-company default, switch on only
            from .companyexplain import default_card
            try:
                got = await asyncio.wait_for(default_card(gw, question, sym1), timeout=max(0.5, until - time.monotonic()))
            except Exception:
                log.warning("ask ladder: the company explainer could not be made; the company card follows", exc_info=True)
                got = None
            if isinstance(got, dict) and str(got.get("text") or "").strip():
                calls = list(got.get("calls") or used)
                return {"rung": "data", "text": str(got["text"]).strip(), "calls": calls, "tools": [n for n, _ in calls],
                        "pages": list(got.get("pages") or []), "level": got.get("level") or "standard",
                        **({"parts": got["parts"]} if got.get("parts") else {}), **({"followups": list(got["followups"])} if got.get("followups") else {})}
        facts = [x for x in lines if x.startswith("- ")]
        if facts and all(_NOT_HELD_LINE.match(x) for x in facts):
            raise _OnlyNotHeld(facts)
        if any(x.strip() and not x.startswith(("Source:", "From FinLit Learn:")) for x in lines):
            from . import pages as P
            links = P.page_links(used) if used else []
            if quick:              # only Learn was searched here, never the filings: no "documents" link
                links = [x for x in links if x.get("to") != "/documents"]
            written = faq_answers(question, lines)        # a Learn FAQ written for this question is shown: FinLit holds the answer (M6-28)
            face = await face_value_of(gw, who, until) if not written and _FACE_RX.search(question or "") else None
            defined = await term_meaning_of(gw, question, who, until) if not written else None
            gap = None if written else unheld(question, lines, face, defined, named=bool(who),
                                              industry=company_industry(more if quick else reads, who))
            kept = None if written else not_kept(question)
            if own and place_gap:                     # #2900: the place's measure is not held; India's figure follows, named as India's
                gap, kept = place_gap, None
            if kept and not gap:
                gap = kept.replace("; nothing is guessed.", "; the nearest facts it has follow.")
            # the no-model intro speaks of how the answer was made, not of the question (the coordinator, 27 Dec 2026): it is no longer printed;
            # the model-failed intro (DATA_INTRO) still says why the answer is not a written one
            lead_in = [intro, ""] if intro != DATA_INTRO_NO_MODEL else []
            head = lead_in + ([gap, ""] if gap else [])
            from . import explain             # the owner's ask (24 Dec 2026): explained, not only stated; off by default (ASK_EXPLAIN)
            shaped = explain.compose(question, lines)
            plain = "\n".join(head + lines).strip()
            # shaped, the answer comes first (the owner's D1): no fixed intro line before it; an honest "not held" gap line still leads
            if gap and own:                           # #2900 r: "Sensex: India's two headline indices ..." as every meaning reads now
                shown_gap = _MEANING_SAID.sub(r"\1: \2", gap).replace(" The nearest facts FinLit has follow.", "")
                if shown_gap != gap:
                    plain = plain.replace(gap, shown_gap, 1)
            else:
                shown_gap = gap
            text = "\n".join(([shown_gap, ""] if gap else []) + _meaning_once(gap, shaped["lines"])).strip() if shaped else plain
            if explain.on() and text.startswith("From FinLit Learn:"):
                text = text[len("From FinLit Learn:"):].strip()           # a bare header is never line one (the coordinator, 27 Dec 2026)
            if explain.on() and not shaped:                               # ALT-07, CMD-11: a heading over only "holds no" points is no line one
                rows = text.split("\n")
                points = [x for x in rows[1:] if x.startswith("- ")]
                if rows and rows[0].rstrip().endswith(":") and points and all(explain._NOT_HELD.search(x) for x in points[:2]):
                    text = "\n".join(rows[1:]).strip()
            # a company's figures are read for a company the question named, and the one industry doc the question names (task #866) for
            # that industry: both are built for the question, so only the open search's Learn lines go through the on-topic guard (train 18,
            # 22 Dec 2026: the guard hid the Fertilizers doc's excerpt from "Which fertilizer companies grew fastest?")
            learn_only = all(n == "search_documents" and not (a or {}).get("industry_doc") for n, a in used)
            # judged on the held lines, never on their layout, nor on a lead this rung wrote itself (a Glossary or registry meaning, the face value):
            # the term's own words would lift the score of off-topic Learn lines (the 623 bank, 26 Dec 2026)
            judged = "\n".join([intro, ""] + lines).strip() if gap and _own_lead(gap) else plain
            score = (topic_score(subject_part(question), _framed_first(judged), " ".join(who)) if learn_only and not written and not held_kept else None) if rules \
                else (topic_score(question, judged, " ".join(who)) if learn_only else None)
            if score is None or score >= _on_topic_min():
                if shaped:                  # judged as read; then the Context and Watch of the doc behind it (ask/nearest, OWN-AI, 24 Dec 2026)
                    from . import nearest
                    extra = await nearest.read_blocks(gw, lines, question, until)
                    reshaped = explain.compose(question, lines + extra) if extra else None
                    if reshaped:
                        shaped = reshaped
                        text = "\n".join(head + shaped["lines"]).strip()
                if explain.on():          # judged as written; shown without a FAQ question that only repeats the member's (OWN-AI, 24 Dec 2026)
                    shown = drop_asked(question, text)
                    if shown != text:
                        text = shown
                        if shaped:
                            shaped = {**shaped, "parts": _drop_in_parts(question, shaped["parts"])}
                if explain.on() and len(set(who)) == 1:      # B7: a one-company reply never opens with the lead-in or the bare card
                    from .companyexplain import face
                    text = face(question, str(who[0]).upper(), text, intro)
                return {"rung": "data", "text": text, "calls": used, "tools": [n for n, _ in used], "pages": shown_pages(links, lines),
                        **({"onTopic": round(score, 3)} if score is not None else {}),
                        **({"parts": shaped["parts"], "followups": shaped["followups"]} if shaped else {}),
                        **({"pieces": shaped["pieces"]} if shaped and shaped.get("pieces") else {})}   # for the general document, built once
            hidden = {"score": round(score, 3), "pages": learn_pages(lines) + links, "gap": gap}      # no line on the question's subject and topic: the honest reply instead
    except _Unnamed:
        pass
    except _OnlyNotHeld as e:
        op = _have_opener(question)
        text, links = have_text(question, who, written=intro != DATA_INTRO_NO_MODEL, opener=op, read_failed=True)   # the reads said only "not held"
        said = " ".join(x[2:].strip() for x in e.args[0])
        from .nearest import opener_leads
        if op and opener_leads(question):        # the meaning is the answer: it first, then what the reads could not give, then the rest
            cut = text.split("\n", op.count("\n") + 1)       # the opener is one line per term asked (a list of terms: several)
            first, rest = "\n".join(cut[:-1]), cut[-1]
            return {"rung": "have", "text": first + "\n" + said + "\n" + rest, "calls": [], "tools": [], "pages": links}
        return {"rung": "have", "text": said + "\n" + text, "calls": [], "tools": [], "pages": links}
    except Exception:
        log.warning("ask ladder: the no-model answer from FinLit's data failed; saying what FinLit has", exc_info=True)
        read_failed = True
    if hidden:
        op = _have_opener(question)
        gap1 = hidden["gap"].split(";")[0].rstrip(".") + "." if hidden.get("gap") else None
        text, links = have_text(question, who, written=intro != DATA_INTRO_NO_MODEL, nearest=hidden["pages"], opener=op, gap=gap1)
        if not op and gap1 and not text.startswith(hidden["gap"].split(";")[0]):   # said once: have_text may already name what is not kept
            text = gap1 + "\n" + text
        return {"rung": "have", "text": text, "calls": [], "tools": [], "pages": links, "offTopic": hidden["score"]}
    text, links = have_text(question, who, written=intro != DATA_INTRO_NO_MODEL, opener=_have_opener(question),
                            read_failed=read_failed)
    return {"rung": "have", "text": text, "calls": [], "tools": [], "pages": links}


_OWN_CASE = re.compile(r"^(?:do|does|can|should|will|would|must|is|are|am)\s(?:i|we|my)\b|\bif (?:i|we)\s", re.I)


def _have_opener(question: str) -> Optional[str]:
    """Behind ASK_EXPLAIN only: the nearest held fact a have-reply opens with (ask/nearest.have_opener); None with the switch off."""
    from . import explain
    if not explain.on():
        return None
    from . import nearest
    if branch_rules() and _OWN_CASE.search(" ".join(str(question or "").split())):
        return None                               # "Do I pay tax if I sell my mutual fund at a loss?": no meaning of "Mutual fund" nobody asked
                                                  # for under the honest line (the coordinator, 29 Dec 2026, 19:35 IST)
    return nearest.have_opener(question)
