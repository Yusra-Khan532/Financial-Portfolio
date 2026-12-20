"""Task #781 (FinLit AI plan D18): the facts FinLit AI keeps about the member, shown and editable (table ai_member_facts, migration 276).

What a member tells FinLit AI to keep ("remember that I invest for 15 years", "remember I avoid tobacco companies", "note that my goal is my
daughter's education in 2035"), in their own words, so later answers can take it into account. Nothing is ever inferred: a fact is kept only when
the member says "remember ..." / "note that ..." in the chat, or adds it in Account > FinLit AI. The member sees every fact there, edits or deletes
any, or clears them all; "forget ..." in the chat deletes the facts that match; "what do you remember about me?" lists them.

  - The member's own: every query filters on user_id; deleted with the account (ON DELETE CASCADE); at most 30 facts of at most 200 characters.
  - Used only in the member's own written answers, in the note with the question (after the cached prompt prefix), with the rule that a fact is
    used only where it helps describe, never to advise. An answer that read the facts is never kept in or served from the shared answer cache.
  - "Remember my FinLit AI questions" switched off (prefs.aiMemory = false) also stops new facts and their use in answers; the kept ones stay
    listed in Account until deleted.
  - A fact that carries a password, OTP or card number is never kept (guard.find)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

MAX_FACTS = 30
MAX_CHARS = 200
KINDS = ("goal", "horizon", "risk", "interest", "avoid", "other")
KIND_LABEL = {"goal": "Goal", "horizon": "Time horizon", "risk": "Risk", "interest": "Interest", "avoid": "Avoid", "other": "Other"}

_REMEMBER = re.compile(r"^(?:(?:please|pls|kindly|hey|ok|okay) )?(?:(?:can|could|would|will) you )?(?:remember|note|keep in mind|take note|don't forget|do not forget)"
                       r"(?: that| this:?| this| for later:?)? (?P<fact>.{3,})$", re.I)
_FORGET = re.compile(r"^(?:(?:please|pls|kindly) )?(?:(?:can|could|would|will) you )?forget(?: that| about| the fact that)? (?P<fact>.{2,})$", re.I)
_FORGET_ALL = re.compile(r"^(?:(?:please|pls) )?forget (?:everything|all)(?: (?:you know|you remember|you kept))?(?: about me)?[.!]?$", re.I)
_WHAT = re.compile(r"\bwhat (?:do|did) you (?:know|remember|keep|have)(?: (?:about|on) me)?\b|\bwhat have you remembered\b|\bmy (?:saved )?facts\b", re.I)
_KIND_WORDS = [("horizon", re.compile(r"\b(?:\d+\s*(?:years?|yrs?)|long[- ]term|short[- ]term|horizon|retire\w*|by 20\d\d)\b", re.I)),
               ("avoid", re.compile(r"\b(?:avoid|don't|do not|never|no |not interested|stay away|exclude)\b", re.I)),
               ("risk", re.compile(r"\b(?:risk|conservative|aggressive|cautious|safe|volatil\w*)\b", re.I)),
               ("goal", re.compile(r"\b(?:goal|saving for|save for|corpus|education|house|wedding|target amount)\b", re.I)),
               ("interest", re.compile(r"\b(?:interested|like|prefer|follow|focus|track|hold|own|invest in)\b", re.I))]


def kind_of(text: str) -> str:
    return next((k for k, rx in _KIND_WORDS if rx.search(text or "")), "other")


def clean(text: str) -> str:
    """One line, at most 200 characters, without the trailing full stop."""
    t = " ".join((text or "").split()).strip().rstrip(".!")
    return t[:MAX_CHARS].rstrip()


def detect(question: str) -> Optional[Dict[str, str]]:
    """{"op": "remember" | "forget" | "forget_all" | "list", "fact"?} for a memory ask in the chat; None for anything else (answered as before).
    A question ("do you remember the Q2 results of TCS?") is not one: the ask starts with the verb."""
    q = " ".join((question or "").split())
    if not q or len(q) > 400:
        return None
    if _FORGET_ALL.match(q):
        return {"op": "forget_all"}
    m = _FORGET.match(q)
    if m:
        return {"op": "forget", "fact": clean(m.group("fact"))}
    m = _REMEMBER.match(q)
    if m and not q.endswith("?"):
        return {"op": "remember", "fact": clean(m.group("fact"))}
    if _WHAT.search(q):
        return {"op": "list"}
    return None


def _row(r: Any) -> Dict[str, Any]:
    return {"id": int(r["id"]), "text": r["text"], "kind": r["kind"], "label": KIND_LABEL.get(r["kind"], "Other"), "source": r["source"],
            "createdAt": r["created_at"].isoformat(), "updatedAt": r["updated_at"].isoformat()}


async def list(pool, user_id: str) -> List[Dict[str, Any]]:  # noqa: A001 - the module's own list of the member's facts
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM ai_member_facts WHERE user_id = $1 ORDER BY created_at, id", user_id)
    return [_row(r) for r in rows]


class Full(Exception):
    pass


async def add(pool, user_id: str, text: str, kind: Optional[str] = None, source: str = "member") -> Dict[str, Any]:
    t = clean(text)
    k = kind if kind in KINDS else kind_of(t)
    async with pool.acquire() as conn:
        async with conn.transaction():
            n = await conn.fetchval("SELECT count(*) FROM ai_member_facts WHERE user_id = $1", user_id)
            same = await conn.fetchrow("SELECT * FROM ai_member_facts WHERE user_id = $1 AND lower(text) = lower($2)", user_id, t)
            if same:
                return _row(same)
            if n >= MAX_FACTS:
                raise Full()
            r = await conn.fetchrow("INSERT INTO ai_member_facts (user_id, text, kind, source) VALUES ($1, $2, $3, $4) RETURNING *", user_id, t, k, source)
    return _row(r)


async def edit(pool, user_id: str, fact_id: int, text: Optional[str], kind: Optional[str]) -> Optional[Dict[str, Any]]:
    async with pool.acquire() as conn:
        r = await conn.fetchrow("UPDATE ai_member_facts SET text = COALESCE($3, text), kind = COALESCE($4, kind), updated_at = now() "
                                "WHERE user_id = $1 AND id = $2 RETURNING *", user_id, fact_id, clean(text) if text is not None else None,
                                kind if kind in KINDS else None)
    return _row(r) if r else None


async def delete(pool, user_id: str, fact_id: int) -> bool:
    async with pool.acquire() as conn:
        res = await conn.execute("DELETE FROM ai_member_facts WHERE user_id = $1 AND id = $2", user_id, fact_id)
    return res == "DELETE 1"


async def clear(pool, user_id: str) -> int:
    async with pool.acquire() as conn:
        res = await conn.execute("DELETE FROM ai_member_facts WHERE user_id = $1", user_id)
    return int(res.split()[-1]) if isinstance(res, str) and res.split()[-1].isdigit() else 0


async def forget(pool, user_id: str, words: str) -> List[str]:
    """Deletes the member's facts that contain the words (or that the words contain), and returns their texts."""
    w = clean(words).lower()
    w = re.sub(r"^(?:i |my |that i |that my )", "", w)
    if len(w) < 2:
        return []
    gone: List[str] = []
    for f in await list(pool, user_id):
        t = f["text"].lower()
        if w in t or (len(t) >= 6 and t in w):
            if await delete(pool, user_id, f["id"]):
                gone.append(f["text"])
    return gone


async def for_answer(pool, user_id: str) -> List[str]:
    """The texts the next written answer may use: none when remembering is switched off. Never raises (an answer never waits on this)."""
    try:
        async with pool.acquire() as conn:
            off = await conn.fetchval("SELECT prefs->>'aiMemory' FROM user_state WHERE user_id = $1", user_id)
            if off == "false":
                return []
            rows = await conn.fetch("SELECT text FROM ai_member_facts WHERE user_id = $1 ORDER BY created_at, id LIMIT $2", user_id, MAX_FACTS)
        return [r["text"] for r in rows]
    except Exception:
        return []


def note(texts: List[str]) -> str:
    """The facts in the note with the question (after the cached prefix): the member's own words, to be used only where they help describe."""
    lines = "\n".join(f"- {t}" for t in texts[:MAX_FACTS])
    return ("What this member asked FinLit AI to remember about them, in their own words (use a fact only where it helps answer this question, "
            "for example to say which figures matter for their stated horizon or what they asked to avoid; never turn it into advice on what to "
            "buy, sell or hold; do not repeat the list):\n" + lines)
