"""The free-quota AI router (Global Desk Part 23, docs/WORLD.md). Every AI call of the desk goes through `Router.call(task, prompt, spec)`:

1. The order. The provider table's rows that serve the task, by the task's priority (Console > AI quotas); a row the daily canary demoted goes last.
2. The data rule. A member-data call (the "ask" task, or any call whose caller says the prompt holds member text) only reaches a row marked for
   member data whose provider kind may receive it (providers.member_allowed): never Gemini's free tier, never OpenRouter's free models.
3. Readiness and quota. A row that is off, has no key, no model id or no client is passed over; then its Redis counters are taken (quota.py):
   the provider day's cap, the 20% morning reserve held for the brief, the per-minute cap, a rest after a 429, a day the provider said is spent.
4. The call. A 429 or quota error moves the call to the next provider (never a retry on the same one); so does any other failure.
5. The checks (validators.py). A failed check retries once on the next provider; a second failure ends at the facts-only result.
6. The floor. When nothing passes, the result is facts-only: no AI text, the given facts, and the line "Summary unavailable right now; the facts
   below are complete".

Every attempt is recorded in the result (`tried`), so a card can say which provider wrote it and the Console can show why. Prompts and answers are
never logged.

The card cache: `card(router, story_id, version, ...)` writes a card once per story version (table ai_cards) and serves the stored one after that,
so page views cost nothing; a facts-only card is tried again after an hour. `brief_done(store)` is what the morning brief (Part 11) calls when it
has run, which releases the morning reserve for the rest of each provider's day.
"""
from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional

from .. import jsonx
from . import clients, providers, validators
from .clients import Prompt, ProviderError, QuotaError
from .quota import Quota
from ..world.wording import LABEL_AI_NOT_REVIEWED

log = logging.getLogger("finlit.ai.router")

AI_LABEL = LABEL_AI_NOT_REVIEWED   # D5: the one copy is finlit/world/wording.py (Part 16)
FACTS_ONLY_NOTE = "Summary unavailable right now; the facts below are complete"
MAX_INVALID = 2                 # the first answer that fails a check, and the one retry on the next provider
DEADLINE_S = 90.0               # no new provider is asked after this long
FACTS_ONLY_RETRY = timedelta(hours=1)
# HTTP answers that turn a request down before any model runs (a retired model id, a bad key): the call is given back (task #798).
UNREAD = frozenset({400, 401, 403, 404})
SKIP_TEXT = {"off": "switched off", "not-built": "client not built", "no-key": "key not set", "no-model": "no model id",
             "public-only": "public text only (member data)", "reserve": "reserve held for the brief", "exhausted": "day's calls used",
             "minute": "minute cap reached", "resting": "rate-limited, resting", "quota": "quota error", "error": "failed",
             "invalid": "failed a check", "deadline": "out of time", "ok": "answered"}


@dataclass
class Result:
    task: str
    ok: bool
    facts_only: bool
    label: str
    data: Any = None
    text: Optional[str] = None
    provider: Optional[str] = None
    facts: Dict[str, Any] = field(default_factory=dict)
    tried: List[Dict[str, str]] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)
    cached: bool = False
    tokens: Dict[str, int] = field(default_factory=dict)     # {"in", "out", "calls"}: every answer of this call, checked or not (Part 13b)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["factsOnly"] = d.pop("facts_only")
        return d


def facts_only(task: str, facts: Optional[Mapping[str, Any]], tried: List[Dict[str, str]], problems: Optional[List[str]] = None,
               tokens: Optional[Dict[str, int]] = None) -> Result:
    return Result(task=task, ok=False, facts_only=True, label=FACTS_ONLY_NOTE, facts=dict(facts or {}), tried=tried, problems=problems or [],
                  tokens=dict(tokens or {}))


class Router:
    def __init__(self, store: Any, http: Any = None, env: Optional[Mapping[str, str]] = None, now: Optional[Callable[[], datetime]] = None,
                 deadline_s: float = DEADLINE_S):
        self.store = store
        self._http = http
        self._own = http is None
        self.env = env if env is not None else providers.env_now()
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.deadline_s = deadline_s
        self.quota = Quota(getattr(store, "redis", None))

    async def http(self):
        if self._http is None:
            self._http = clients.make_http()
        return self._http

    async def close(self) -> None:
        if self._http is not None and self._own:
            await self._http.aclose()
            self._http = None

    async def __aenter__(self) -> "Router":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def rows(self) -> List[Dict[str, Any]]:
        return await providers.load(self.store.pool)

    async def model_for(self, row: Mapping[str, Any]) -> str:
        """The row's model id (Console data). For FinLit AI's own engine an empty id means the model chosen in Console > FinLit AI."""
        m = (row.get("model_id") or "").strip()
        if m or row.get("provider") != "anthropic":
            return m
        from ..ask import engine
        from ..config import get_settings
        st = get_settings()
        try:
            return engine.claude_model(st, await engine.setting(self.store.pool))
        except Exception:
            return st.ask_model

    async def call(self, task: str, prompt: Prompt, spec: Optional[validators.Spec] = None, member_data: bool = False,
                   facts: Optional[Mapping[str, Any]] = None) -> Result:
        if task not in providers.TASKS and task != "canary":
            raise ValueError(f"unknown task {task!r}")
        member = member_data or task in providers.MEMBER_TASKS
        spec = spec or validators.Spec()
        if facts is not None and spec.facts is None:
            spec.facts = facts
        shown = dict(facts if facts is not None else (spec.facts or {}))     # the facts the card shows (and the facts-only floor)
        tried: List[Dict[str, str]] = []
        problems: List[str] = []
        spent: Dict[str, int] = {}
        invalid = 0
        started = time.monotonic()
        try:
            rows = providers.order(await self.rows(), task)
        except Exception:
            log.warning("ai router: the provider table could not be read; facts only", exc_info=True)
            return facts_only(task, shown, [{"provider": "-", "outcome": "error", "detail": "provider table unreadable"}])
        brief_last = await self.quota.brief_last() if self.quota.redis is not None else None

        def note(row, outcome, detail=""):
            tried.append({"provider": str(row["id"]), "outcome": outcome, "detail": detail or SKIP_TEXT.get(outcome, outcome)})

        for row in rows:
            if member and not providers.member_allowed(row):
                note(row, "public-only")
                continue
            state, detail = providers.readiness(row, self.env)
            if state != "ready":
                note(row, state, detail)
                continue
            if time.monotonic() - started > self.deadline_s:
                note(row, "deadline")
                break
            now = self.now()
            if self.quota.redis is not None:
                ok, outcome, detail = await self.quota.take(row, task, now, brief_last)
                if not ok:
                    note(row, outcome, detail)
                    continue
            kind = providers.kind_of(row)
            try:
                model = await self.model_for(row)
                from . import ledger      # task #780 (plan F0): every routed call measured, the failed ones too
                async with ledger.timed(f"router:{task}", str(getattr(kind, "name", None) or row["id"]), model, route=f"router:{task}") as rec:
                    reply = await clients.complete(await self.http(), kind, model, prompt, self.env)
                    rec.usage = {"input": int((reply.usage or {}).get("in") or 0), "output": int((reply.usage or {}).get("out") or 0)}
            except QuotaError as e:
                if self.quota.redis is not None:
                    await self.quota.quota_hit(row, now, e.daily, e.retry_after, e.detail)
                note(row, "quota", e.detail)
                continue
            except ProviderError as e:
                await self._outcome(row, now, "error")
                if e.status in UNREAD and self.quota.redis is not None:
                    await self.quota.give_back(row, now)
                note(row, "error", e.detail)
                continue
            if self.quota.redis is not None:
                await self.quota.note_headers(row, reply.headers, now)
            spent["calls"] = spent.get("calls", 0) + 1
            for k, v in (getattr(reply, "usage", None) or {}).items():
                spent[k] = spent.get(k, 0) + int(v or 0)
            checked = validators.check(reply.text, spec)
            if not member:      # task #782 (plan F1): public inputs only (news and market facts); a call that may hold member text is never kept
                from . import pairs
                pairs.keep(f"router:{task}", model, f"{prompt.system}\n\n{prompt.user}", reply.text, "failed" if checked.problems else "passed",
                           {"problems": len(checked.problems)}, {"task": task, "provider": str(row["id"])})
            if checked.problems:
                invalid += 1
                problems += checked.problems
                await self._outcome(row, now, "invalid")
                note(row, "invalid", "; ".join(checked.problems)[:300])
                if invalid >= MAX_INVALID:
                    break
                continue
            await self._outcome(row, now, "ok")
            note(row, "ok")
            return Result(task=task, ok=True, facts_only=False, label=AI_LABEL, data=checked.data, text=reply.text, provider=str(row["id"]),
                          facts=shown, tried=tried, tokens=spent)
        if self.quota.redis is not None:      # Part 12: the day's facts-only results, for Console > World health
            await self.quota.facts_only(task, self.now())
        return facts_only(task, shown, tried, problems, spent)

    async def _outcome(self, row, now, what) -> None:
        if self.quota.redis is not None:
            await self.quota.outcome(row, now, what)


async def brief_done(store: Any, now: Optional[datetime] = None) -> None:
    """The morning brief has run: the 20% reserve is released for the rest of each provider's current day."""
    await Quota(store.redis).mark_brief(now or datetime.now(timezone.utc))


# ---------------------------------------------------------------------------------------------------- the card cache
async def card(router: Router, story_id: str, version: str, prompt: Prompt, spec: Optional[validators.Spec] = None,
               facts: Optional[Mapping[str, Any]] = None, task: str = "card") -> Result:
    """A story's card for this version: the stored one when there is one (a facts-only one only within the hour), else written once and stored.
    Story cards are public text: never a member-data call."""
    pool = router.store.pool
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT result, provider, facts_only, created_at FROM ai_cards WHERE story_id = $1 AND version = $2 AND task = $3",
                                  story_id, version, task)
    if row is not None and (not row["facts_only"] or router.now() - row["created_at"] < FACTS_ONLY_RETRY):
        d = row["result"]
        d = jsonx.loads(d) if isinstance(d, (str, bytes)) else d
        d["facts_only"] = d.pop("factsOnly", d.get("facts_only", False))
        return Result(**{**{k: v for k, v in d.items() if k in Result.__dataclass_fields__}, "cached": True})
    res = await router.call(task, prompt, spec, member_data=False, facts=facts)
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_cards (story_id, version, task, result, provider, facts_only, created_at) VALUES ($1, $2, $3, $4::jsonb, $5, $6, now()) "
                           "ON CONFLICT (story_id, version, task) DO UPDATE SET result = $4::jsonb, provider = $5, facts_only = $6, created_at = now()",
                           story_id, version, task, jsonx.dumps(res.to_dict()).decode(), res.provider, res.facts_only)
    return res
