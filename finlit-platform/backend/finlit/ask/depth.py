"""Answering levels (the owner, 7 Dec 2026: "remove the limit of answer content as in answers everything is not covered, think more how answer can
be more best as multibag gives best answers and have proper strategies of answering level").

Until now every answer was held to about 200 words in 2 to 4 sections of 1 to 3 points ("say less rather than stop half-way"), so a question with
several parts lost some of them, and a long answer was cut by the model's deadline while it was still being written. Now each question gets one of
three levels, each with its own shape, reading plan, time, room and thinking effort:

- brief: one figure, a definition, a how-to, a greeting, a yes or no fact. One to four sentences or steps.
- standard: a focused question (one aspect of a company, one fund, why something moved, one economic reading). A lead line, then as many
  numbered sections as the question needs (usually 3 to 6), every part of it answered; about 250 to 600 words.
- deep: an analysis (how a company is doing overall, its health, outlook or strengths and weaknesses, a thesis), several companies or periods, a
  bridge or reconciliation, a sector or the economy in full, or the member asked for detail ("in detail", "deep dive", "explain fully", "vistar
  se"), or pressed Go deeper. Key takeaways first, then complete sections (with tables for figures over several periods or companies), what to
  watch, and the stance where a reading is asked; about 600 to 1,500 words.

The member may also choose (the panel's Auto / Brief / Detailed, and Go deeper under an answer); Auto lets the question decide. Every level keeps
the same rules (sources on every figure, no advice, dates, India time); what changes is how much is read and written. The level is said in the note
with the question, never in the cached instructions, so the cached prefix stays the same for everyone."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Optional

from . import service

LEVELS = ("brief", "standard", "deep")
CHOICES = ("auto", "brief", "standard", "deep")
LABEL = {"brief": "Brief", "standard": "Standard", "deep": "Detailed"}

# The member asks for detail, in English or Hinglish.
DETAIL = re.compile(
    r"\b(in (?:full )?detail|detailed|in depth|in-depth|deep ?dive|deeper|thorough(?:ly)?|comprehensive(?:ly)?|complete (?:analysis|picture|view|breakdown)"
    r"|full (?:analysis|picture|report|breakdown|details?|story)|everything about|all about|explain (?:fully|everything|in detail)|elaborate|"
    r"step[- ]by[- ]step|tell me more|more details?|analy[sz]e|analysis of|fundamental analysis|research (?:report|note)|investment (?:thesis|case)"
    r"|bull (?:and|&|vs\.?) bear|pros and cons|strengths? and weaknesse?s|swot|vistar se|detail (?:me|mein|main)|poori (?:jaankari|detail)"
    r"|sab kuch (?:batao|bata)|achhe se samjhao|pura (?:analysis|detail))\b", re.I)
# The member asks for little.
SHORT = re.compile(r"\b(in (?:one|a) (?:line|word|sentence)|one[- ]liner|briefly|in short|short answer|quick(?:ly)?|just (?:the|tell)|tl;?dr|"
                   r"in brief|ek line|short me(?:in)?)\b", re.I)
# An open reading of a company or the market: how it is doing, its health, outlook, prospects.
OPEN_READING = re.compile(
    r"\b(how (?:is|are|has|have) .{2,40} (?:doing|performing|placed|positioned)|is .{2,40} (?:fundamentally )?(?:strong|good|healthy|sound|undervalued|"
    r"overvalued|expensive|cheap)|(?:financial )?health of|outlook (?:for|of|on)|future (?:prospects|outlook|of)|prospects of|growth story|"
    r"business model|moat|competitive (?:advantage|position)|kaisa hai|kaisi hai|kaise hai)\b", re.I)
# Shapes that are short by nature (ask/blueprints.py).
BRIEF_KINDS = ("lookup", "concept", "howto", "greeting")
DEEP_KINDS = ("company", "bank", "risks", "bank_risk", "valuation", "sector", "economy")


def level_of(question: str, shape_kind: Optional[str] = None, intent: Optional[str] = None, heavy: bool = False,
             chosen: Optional[str] = None) -> str:
    """The level for this answer. The member's own choice wins (Brief, Standard, Detailed); else the question's words, then its kind. Pure: tested."""
    if chosen in LEVELS:
        return str(chosen)
    q = question or ""
    if DETAIL.search(q):
        return "deep"
    if SHORT.search(q):
        return "brief"
    if shape_kind == "greeting":
        return "brief"
    if heavy:
        return "deep"
    if shape_kind in ("lookup", "howto"):
        return "brief"
    if shape_kind == "concept":
        return "standard" if len(q.split()) > 12 or (intent or "").upper() in ("EXP", "EDU") else "brief"
    if OPEN_READING.search(q) and shape_kind in DEEP_KINDS + (None, "compare"):
        return "deep"
    if shape_kind in ("compare", "compare_concept"):
        return "standard"
    return "standard"


_PLAN = ("Before you write, list to yourself every part the question asks (each company, period, measure and sub-question) and read what each "
         "needs. Every part gets an answer, or a plain line saying it is not available and why. Never drop a part to keep the answer short.")
NOTES = {
    "brief": ("Answer level: Brief. Answer in one to four sentences (or up to five numbered steps for a how-to): the direct answer first, with its "
              "figure, date and [source]. No sections. If the question has more than one part, answer each part in its own sentence. A comparison "
              "with a table (task #628): the one-line answer comes first, then the table, as at every level."),
    "standard": ("Answer level: Standard. " + _PLAN + " Write one lead line that answers the question directly, then as many numbered sections as "
                 "the question needs, usually 3 to 6, each with 2 to 5 points; a point may be one or two sentences when the reason behind a figure "
                 "matters. About 250 to 600 words. A table when you give the same figures for three or more periods or two or more companies."),
    "deep": ("Answer level: Detailed. " + _PLAN + " Read more than usual: the company card, the financials over several years and the latest "
             "quarter, the latest results filing, presentation or call, and the web for what FinLit does not hold. Write: one lead line; then "
             "\"Key takeaways\" as 3 to 5 points; then numbered sections that cover everything a careful analyst would (for a company: the "
             "business and what drives it, growth over 3 to 5 years and the latest quarter, profitability and returns, balance sheet and cash "
             "flow, valuation against its own history and peers, what management said against what it delivered, risks, and what to watch next; "
             "for other questions, the sections that question needs). Put figures over several years, quarters or companies in a table. "
             "Explain the why behind each change in a sentence. About 600 to 1,500 words; complete beats short, with no filler."),
}


def note(level: str) -> str:
    return NOTES.get(level, NOTES["standard"])


# The time, room and thinking each level gets. Reading is bounded by the budget's deadline and tools_until; writing that has started may run on to
# write_until (service.WRITE_GRACE_*), so a long answer is never cut while it is being written. All within the panel's wait (askAi: 120 s before the
# first word, up to 240 s once the answer is being written).
WRITE_UNTIL = {"brief": 60.0, "standard": 110.0, "deep": 170.0}
MAX_TOKENS = {"brief": 4000, "standard": 8000, "deep": 14000}
_EFFORT = ("low", "medium", "high")


def budget(level: str, base: "service.Budget") -> "service.Budget":
    """The budget for the level: deep reads like a heavy question (more rounds and time); every level may finish writing up to its write_until."""
    b = service.HEAVY if level == "deep" and not base.heavy else base
    return replace(b, write_until=max(b.deadline, WRITE_UNTIL.get(level, WRITE_UNTIL["standard"])))


def max_tokens(level: str, st: Any) -> int:
    """Room for one request's thinking, tool calls and answer: at least the server's ASK_MAX_TOKENS, more for longer levels (at most 16,000)."""
    return min(16000, max(int(getattr(st, "ask_max_tokens", service.MAX_TOKENS) or service.MAX_TOKENS), MAX_TOKENS.get(level, 8000)))


def effort(level: str, base: str) -> str:
    """A deep answer thinks at least at medium; the others keep the server's setting."""
    if level == "deep" and base in _EFFORT and _EFFORT.index(base) < 1:
        return "medium"
    return base


# What a finished answer of each level may look like (ask/shape.py): sections and words.
LIMITS = {"brief": {"words": 120, "sections": 0}, "standard": {"words": 750, "sections": 7}, "deep": {"words": 1900, "sections": 12}}
