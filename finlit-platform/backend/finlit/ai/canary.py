"""The daily canary of the AI router (Part 23, docs/WORLD.md; job ai-canary, docs/JOBS.md).

A small fixed set (five public headlines, each with its candidate entities and its figures) goes through every enabled provider that has its key
and model id, as ONE batched call per provider, so the canary costs one call a day of each provider's quota. Each item is scored right only when
the driver and the direction are the expected ones, the entities include the expected ids and come only from the candidates, and the one-line
summary passes the number and wording checks. The score is the share of items right.

A provider is demoted (moved to the end of every task's order, and said so in Console > AI quotas) when its score is below 0.6, or when it fell
by 0.4 or more since its last run; a demoted provider whose score is back at 0.8 or above is restored. A provider that could not answer (quota,
error) keeps its standing: the canary measures quality, not availability, and the router already moves past a provider that does not answer.

With no provider configured (no keys set, the state on the day this ships) the run records "no provider configured" and completes: the job never
fails for want of a key.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional

from .. import jsonx
from . import clients, providers, validators
from .clients import Prompt, ProviderError, QuotaError
from .quota import Quota
from .router import Router

log = logging.getLogger("finlit.ai.canary")

DEMOTE_BELOW = 0.6
DEMOTE_DROP = 0.4
RESTORE_AT = 0.8
NO_PROVIDER = "no provider configured"
DRIVERS = ("oil", "rates", "currency", "metals", "equity", "trade")

# The fixed set. Ids follow Part 2's dictionary (co:, cmd:, cb:, fac:, cur:, idx:, org:); each item offers more candidates than it needs.
SET: List[Dict[str, Any]] = [
    {"n": 1, "headline": "Brent crude rises 3.1% to $78.40 a barrel after OPEC+ extends output cuts",
     "candidates": {"cmd:brent": "Brent crude oil", "org:opec": "OPEC+", "co:ONGC": "Oil and Natural Gas Corporation", "cty:SA": "Saudi Arabia"},
     "facts": {"move_pct": 3.1, "price": 78.40}, "expect": {"driver": "oil", "direction": "up"}, "needs": ["cmd:brent"]},
    {"n": 2, "headline": "RBI keeps the repo rate unchanged at 5.25%",
     "candidates": {"cb:rbi": "Reserve Bank of India", "fac:in-repo": "RBI repo rate", "cur:INR": "Indian rupee", "co:SBIN": "State Bank of India"},
     "facts": {"repo": 5.25}, "expect": {"driver": "rates", "direction": "flat"}, "needs": ["cb:rbi"]},
    {"n": 3, "headline": "Rupee weakens to 90.12 per US dollar as US yields climb",
     "candidates": {"cur:INR": "Indian rupee", "cur:USD": "US dollar", "fac:us-10y": "US 10-year Treasury yield", "cb:fed": "Federal Reserve"},
     "facts": {"usdinr": 90.12}, "expect": {"driver": "currency", "direction": "down"}, "needs": ["cur:INR"]},
    {"n": 4, "headline": "Gold climbs 1.2% to $4,210 an ounce",
     "candidates": {"cmd:gold": "Gold", "cmd:silver": "Silver", "co:TITAN": "Titan Company", "cur:USD": "US dollar"},
     "facts": {"move_pct": 1.2, "price": 4210}, "expect": {"driver": "metals", "direction": "up"}, "needs": ["cmd:gold"]},
    {"n": 5, "headline": "Nifty 50 slips 0.8% to 25,770",
     "candidates": {"idx:NIFTY50": "Nifty 50 index", "idx:SENSEX": "BSE Sensex", "co:RELIANCE": "Reliance Industries", "cb:rbi": "Reserve Bank of India"},
     "facts": {"move_pct": 0.8, "level": 25770, "index_size": 50}, "expect": {"driver": "equity", "direction": "down"}, "needs": ["idx:NIFTY50"]},
]

SCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "minItems": 1, "items": {
    "type": "object", "required": ["n", "driver", "direction", "entities", "summary"],
    "properties": {"n": {"type": "integer"}, "driver": {"type": "string"}, "direction": {"type": "string", "enum": ["up", "down", "flat"]},
                   "entities": {"type": "array", "items": {"type": "string"}}, "summary": {"type": "string", "maxLength": 300}}}}}}

SYSTEM = ("You label financial news headlines for a news desk. Answer with JSON only. Describe what happened; never give investment advice. "
          "Use only the entity ids offered for each headline, and only numbers that appear in the headline.")


def prompt() -> Prompt:
    lines = [f"Drivers: {', '.join(DRIVERS)}. Direction is the direction of the headline's main figure: up, down or flat.",
             'Return {"items": [{"n": <number>, "driver": <one driver>, "direction": "up|down|flat", "entities": [<ids>], "summary": <one sentence>}]}.', ""]
    for it in SET:
        cands = "; ".join(f"{k} = {v}" for k, v in it["candidates"].items())
        lines.append(f"{it['n']}. {it['headline']}\n   Entity ids: {cands}")
    return Prompt(system=SYSTEM, user="\n".join(lines), max_tokens=900, json=True, temperature=0.0)


def score(text: str) -> Dict[str, Any]:
    """{"score", "passed", "total", "detail": [per item: right?, why not]} for one provider's answer."""
    total = len(SET)
    try:
        data = validators.parse(text)
    except ValueError:
        return {"score": 0.0, "passed": 0, "total": total, "detail": [{"n": 0, "ok": False, "why": "the answer is not JSON"}]}
    bad = validators.schema_problems(data, SCHEMA)
    items = {i.get("n"): i for i in (data.get("items") or []) if isinstance(i, dict)} if isinstance(data, dict) else {}
    detail = []
    for it in SET:
        got = items.get(it["n"])
        why: List[str] = []
        if got is None:
            why.append("missing")
        else:
            for k, want in it["expect"].items():
                if got.get(k) != want:
                    why.append(f"{k} {got.get(k)!r}, expected {want!r}")
            ents = [e for e in (got.get("entities") or []) if isinstance(e, str)]
            keep, dropped = validators.only_candidates(ents, list(it["candidates"]))
            if dropped:
                why.append(f"not a candidate: {', '.join(dropped)}")
            if not set(it["needs"]) <= set(keep):
                why.append(f"missing {', '.join(sorted(set(it['needs']) - set(keep)))}")
            summary = str(got.get("summary") or "")
            why += validators.number_problems(summary, it["facts"])
            why += [f"wording: {p}" for p in validators.wording.problems(summary)]
        detail.append({"n": it["n"], "ok": not why, "why": "; ".join(why)[:200]})
    passed = sum(1 for d in detail if d["ok"])
    if bad and not passed:
        detail.insert(0, {"n": 0, "ok": False, "why": ("schema: " + "; ".join(bad))[:200]})
    return {"score": round(passed / total, 3), "passed": passed, "total": total, "detail": detail}


def standing(row: Mapping[str, Any], new: float) -> Dict[str, Any]:
    """Whether a provider is demoted after this score, and why."""
    prev = row.get("canary_score")
    if new < DEMOTE_BELOW:
        return {"demoted": True, "reason": f"Canary score {new:.0%}, below {DEMOTE_BELOW:.0%}"}
    if prev is not None and new <= float(prev) - DEMOTE_DROP + 1e-9:
        return {"demoted": True, "reason": f"Canary score fell from {float(prev):.0%} to {new:.0%}"}
    if row.get("demoted") and new < RESTORE_AT:
        return {"demoted": True, "reason": row.get("demoted_reason") or "Still below the restore mark"}
    return {"demoted": False, "reason": ""}


async def _record(pool, provider_id: Optional[str], result: Optional[Dict[str, Any]], demoted: bool, note: str) -> None:
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_canary_runs (provider_id, score, passed, total, demoted, note, detail) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)",
                           provider_id, (result or {}).get("score"), (result or {}).get("passed"), (result or {}).get("total"), demoted, note[:300],
                           jsonx.dumps((result or {}).get("detail") or []).decode())


@_ai_feature("router_canary")   # task #794 (F2): its outside AI calls follow this feature's mode
async def run(store: Any, max_minutes: float = 4.0, http: Any = None, env: Optional[Mapping[str, str]] = None,
              now: Optional[datetime] = None) -> Dict[str, Any]:
    """One canary run over every enabled provider. Always completes: {"status": "ok" | "partial", ...}."""
    router = Router(store, http=http, env=env)
    env = router.env
    started = time.monotonic()
    rows = await providers.load(store.pool)
    ready = [r for r in rows if providers.readiness(r, env)[0] == "ready"]
    skipped = {str(r["id"]): providers.readiness(r, env)[0] for r in rows if r not in ready}
    if not ready:
        await _record(store.pool, None, None, False, NO_PROVIDER)
        return {"status": "ok", "note": NO_PROVIDER, "providers": {}, "skipped": skipped}
    out: Dict[str, Any] = {}
    quota = Quota(getattr(store, "redis", None))
    p = prompt()
    try:
        for row in ready:
            pid = str(row["id"])
            if time.monotonic() - started > max_minutes * 60:
                out[pid] = {"outcome": "deadline"}
                continue
            t = now or datetime.now(timezone.utc)
            if quota.redis is not None:
                ok, outcome, detail = await quota.take(row, "canary", t)
                if not ok:
                    out[pid] = {"outcome": outcome, "detail": detail}
                    await _record(store.pool, pid, None, bool(row.get("demoted")), f"no answer: {detail}")
                    continue
            try:
                reply = await clients.complete(await router.http(), providers.kind_of(row), await router.model_for(row), p, env)
            except QuotaError as e:
                if quota.redis is not None:
                    await quota.quota_hit(row, t, e.daily, e.retry_after, e.detail)
                out[pid] = {"outcome": "quota", "detail": e.detail}
                await _record(store.pool, pid, None, bool(row.get("demoted")), f"no answer: {e.detail}")
                continue
            except ProviderError as e:
                out[pid] = {"outcome": "error", "detail": e.detail}
                await _record(store.pool, pid, None, bool(row.get("demoted")), f"no answer: {e.detail}")
                continue
            if quota.redis is not None:
                await quota.note_headers(row, reply.headers, t)
            res = score(reply.text)
            st = standing(row, res["score"])
            async with store.pool.acquire() as conn:
                await conn.execute("UPDATE ai_providers SET canary_prev = canary_score, canary_score = $2, canary_at = now(), demoted = $3, demoted_reason = $4 "
                                   "WHERE id = $1", pid, res["score"], st["demoted"], st["reason"])
            await _record(store.pool, pid, res, st["demoted"], st["reason"] or "")
            out[pid] = {"outcome": "scored", "score": res["score"], "passed": res["passed"], "total": res["total"], "demoted": st["demoted"]}
    finally:
        await router.close()
    answered = sum(1 for v in out.values() if v["outcome"] == "scored")
    return {"status": "ok" if answered == len(ready) else "partial", "providers": out, "skipped": skipped,
            "demoted": sorted(k for k, v in out.items() if v.get("demoted"))}
