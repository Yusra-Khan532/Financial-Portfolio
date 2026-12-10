"""The provider table of the AI router (Part 23, docs/WORLD.md) and what is fixed in code about each provider kind.

What code fixes, per KIND: the address the call goes to, the environment names of its key (names only; the values live in /opt/finlit/.env.aws),
whether a call can be made at all (a kind whose client is not built yet is listed and skipped), and whether the kind may ever receive member
text. The Console cannot change any of these, so an administrator's edit can never send a key to another host, or member text to a provider
whose free tier keeps or trains on it (the data rule, D9: never Gemini's free tier, never OpenRouter's free models).

What the Console edits, per ROW of ai_providers (migration 185): the model id (Console data only: model ids are never named in code), the daily and
per-minute caps, the reset clock, the data class (public only, or member data too, where the kind allows it), the priority per task, the on/off
switch and a note. Every edit is kept in the audit log (ai/api.py).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Tuple

# The tasks the router serves, with the part that calls each. "ask" carries member text (a member's question, watchlist or portfolio) and is
# always a member-data call; any other task becomes one when its caller says the prompt holds member text.
TASKS: Dict[str, str] = {
    "card": "Impact-card prose (Part 15)",
    "classify": "Batched classification of ambiguous stories (Part 15)",
    "impact_card": "Gated impact cards v2: evidenced sector and company lines (Part 15)",
    "brief": "Pre-open brief and evening wrap prose (Part 11)",
    "extract": "Annual-report exposure extraction (Part 13b)",
    "ask": "Member questions about world stories (Part 20)",
}
MEMBER_TASKS = ("ask",)

# When each provider's day turns over. Workers AI resets at 00:00 UTC (05:30 IST); Gemini at midnight Pacific (13:30 IST in winter, 12:30 IST in
# summer); Groq and SambaNova report their own remaining calls and reset time in response headers, counted here per UTC day as well.
CLOCKS: Dict[str, str] = {
    "pacific-midnight": "Midnight Pacific (13:30 IST in winter, 12:30 IST in summer)",
    "utc-midnight": "Midnight UTC (05:30 IST)",
    "ist-midnight": "Midnight IST",
    "headers": "From the provider's response headers (counted per UTC day)",
}
DATA_CLASSES = ("public", "member")


@dataclass(frozen=True)
class Kind:
    name: str
    label: str
    style: str                       # openai (chat completions), gemini, anthropic, none (client not built yet)
    base: str                        # the address, fixed here; {account} is filled from the account variable
    keys: Tuple[str, ...]            # environment names: the key first, then any other value the address needs
    member_ok: bool                  # may ever receive member text (the provider does not keep or train on it)
    json_mode: bool = False          # the provider takes a "JSON only" switch
    why: str = ""


KINDS: Dict[str, Kind] = {
    "groq": Kind("groq", "Groq", "openai", "https://api.groq.com/openai/v1", ("GROQ_API_KEY",), True, json_mode=True,
                 why="Groq does not retain customer data by default and offers zero data retention."),
    "gemini": Kind("gemini", "Google Gemini (free tier)", "gemini", "https://generativelanguage.googleapis.com/v1beta", ("WORLD_GEMINI_API_KEY",), False,
                   json_mode=True, why="Gemini's free tier uses inputs to improve Google's products: public text only. The desk has its own project, "
                                       "separate from company briefs and earnings calls."),
    "workers-ai": Kind("workers-ai", "Cloudflare Workers AI", "openai", "https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1",
                       ("CLOUDFLARE_AI_TOKEN", "CLOUDFLARE_ACCOUNT_ID"), False, why="Public text only (the plan's data rule)."),
    "sambanova": Kind("sambanova", "SambaNova Cloud", "openai", "https://api.sambanova.ai/v1", ("SAMBANOVA_API_KEY",), False,
                      why="Public text only (the plan's data rule)."),
    "openrouter": Kind("openrouter", "OpenRouter", "openai", "https://openrouter.ai/api/v1", ("OPENROUTER_API_KEY",), False,
                       why="OpenRouter's free models may route to providers that keep inputs: public text only."),
    "anthropic": Kind("anthropic", "FinLit AI's engine", "anthropic", "https://api.anthropic.com/v1", ("ANTHROPIC_API_KEY",), True,
                      why="The engine FinLit AI already uses for members' questions."),
    "perplexity": Kind("perplexity", "Perplexity", "openai", "https://api.perplexity.ai", ("PERPLEXITY_API_KEY",), False,
                       why="The same key as FinLit AI's Perplexity engine (ask/perplexity_engine.py); here public text only (the plan's data rule): "
                           "member questions reach Perplexity only through FinLit AI's own engine, under its rules."),
    "bedrock": Kind("bedrock", "Amazon Bedrock", "none", "", (), True, why="Client not built yet."),
}

_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,119}$")
MAX_CAP = 1_000_000
MAX_PRIORITY = 20
ROW_FIELDS = ("id", "provider", "label", "model_id", "daily_cap", "minute_cap", "reset_clock", "data_class", "priorities", "enabled", "note",
              "canary_score", "canary_prev", "canary_at", "demoted", "demoted_reason", "updated_by", "updated_at")


def kind_of(row: Mapping[str, Any]) -> Optional[Kind]:
    return KINDS.get(str(row.get("provider") or ""))


def priorities(row: Mapping[str, Any]) -> Dict[str, int]:
    p = row.get("priorities") or {}
    if isinstance(p, (str, bytes)):
        try:
            p = json.loads(p)
        except ValueError:
            p = {}
    out = {k: int(v) for k, v in dict(p).items() if k in TASKS and isinstance(v, (int, float)) and not isinstance(v, bool)}
    if "impact_card" not in out and "card" in out:      # Part 15: a row that writes story cards serves the gated impact cards in the same place
        out["impact_card"] = out["card"]                # until Console gives it its own (migration 213 writes it into the table too)
    return out


def keys_set(kind: Optional[Kind], env: Mapping[str, str]) -> bool:
    return bool(kind and kind.keys and all(str(env.get(k, "") or "").strip() for k in kind.keys))


def member_allowed(row: Mapping[str, Any]) -> bool:
    """The data rule: member text only to a row marked for member data whose kind may ever receive it (both must say yes)."""
    k = kind_of(row)
    return bool(k and k.member_ok and row.get("data_class") == "member")


def readiness(row: Mapping[str, Any], env: Mapping[str, str]) -> Tuple[str, str]:
    """(state, detail) before any quota is looked at: ready, off, not-built, no-key, no-model."""
    k = kind_of(row)
    if not row.get("enabled"):
        return "off", "Switched off in the Console"
    if k is None or k.style == "none":
        return "not-built", "Its client is not built yet"
    if not keys_set(k, env):
        return "no-key", "Not set on the server: " + ", ".join(n for n in k.keys if not str(env.get(n, "") or "").strip())
    if not (row.get("model_id") or "").strip() and k.style != "anthropic":
        return "no-model", "No model id chosen in the Console"
    return "ready", ""


def order(rows: List[Mapping[str, Any]], task: str) -> List[Mapping[str, Any]]:
    """The rows that serve a task, in their order: not demoted first, then by the task's priority, then by id. A demoted row goes last."""
    serving = [r for r in rows if task in priorities(r)]
    return sorted(serving, key=lambda r: (bool(r.get("demoted")), priorities(r)[task], str(r["id"])))


def edit_problems(row: Mapping[str, Any], body: Mapping[str, Any]) -> List[str]:
    """What is wrong with a Console edit of a row (empty when it is sound)."""
    out: List[str] = []
    k = kind_of(row)
    m = body.get("modelId")
    if m is not None and m != "" and not _MODEL.match(str(m)):
        out.append("The model id may hold letters, digits and . _ : / @ + - only (at most 120).")
    for f, label in (("dailyCap", "daily cap"), ("minuteCap", "per-minute cap")):
        v = body.get(f)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= MAX_CAP):
            out.append(f"The {label} must be a whole number from 0 to {MAX_CAP:,}.")
    c = body.get("resetClock")
    if c is not None and c not in CLOCKS:
        out.append(f"The reset clock must be one of: {', '.join(CLOCKS)}.")
    d = body.get("dataClass")
    if d is not None:
        if d not in DATA_CLASSES:
            out.append("The data class must be public or member.")
        elif d == "member" and not (k and k.member_ok):
            out.append(f"{k.label if k else row.get('provider')} may receive public text only. {k.why if k else ''}".strip())
    p = body.get("priorities")
    if p is not None:
        if not isinstance(p, dict):
            out.append("Priorities must map a task to a number.")
        else:
            for t, v in p.items():
                if t not in TASKS:
                    out.append(f"Unknown task {t!r}: one of {', '.join(TASKS)}.")
                elif not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= MAX_PRIORITY:
                    out.append(f"The priority for {t} must be a whole number from 1 to {MAX_PRIORITY}.")
    return out


async def load(pool) -> List[Dict[str, Any]]:
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM ai_providers ORDER BY id")
    return [dict(r) for r in rows]


def env_now() -> Mapping[str, str]:
    return os.environ
