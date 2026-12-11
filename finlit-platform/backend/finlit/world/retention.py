"""How long the Global Desk keeps its audit rows and run logs, and the nightly housekeeping that enforces it (Part 16, task #645, D108).

    audit rows, 400 days    impact_cards (Part 15's audit table: every v2 card with its evidence, answer, linter result and review), ai_cards
                            (the AI router's stored answers for world tasks: story and wire summaries), world_gold_runs (Part 12's nightly
                            scores, kept for a year of comparison) and world_briefs (Part 11's editions, once Part 11 is in)
    run logs, 90 days       world_classify_runs (each run of world-classify), ai_canary_runs (the router's daily canary)

400 days is the period Part 15's trigger already holds impact_cards to (a card younger than that cannot be deleted at all): a full year of cards
can be read back, compared with the same season a year later, and checked after any complaint. 90 days covers a quarter of runs for spotting a
slow drift, as Part 15 set for world_classify_runs.

Never deleted, whatever their age (a row a published card or story still needs):
  * impact_cards: the card a story shows now (its newest published or approved card) and any card still waiting for review;
  * ai_cards: the stored answer of a story's current version, and of a wire item still in news_items (only the world tasks' rows, keyed
    story: or wire:, are ever pruned);
  * world_gold_runs, world_classify_runs: the newest run (Console > World health and the methodology page read it);
  * ai_canary_runs: each provider's newest run (Console > AI quotas reads it);
  * world_briefs: the newest morning and evening edition.

Enforced in the world-gold job's housekeeping step (21:40 IST every night: rules only, outside the sector job's 03:30 to 07:30 IST morning hours
and before its Saturday 23:00 start), in batches of 5,000 rows, at most 4 batches a table a night, each statement under a 30-second limit; a
table that cannot be pruned is reported and the rest go on. The world-gold job's own result never depends on it (worker.py).
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
log = logging.getLogger("finlit.world.retention")

BATCH = 5000
MAX_BATCHES = 4
META_KEY = "retention:last"


@dataclass(frozen=True)
class Rule:
    table: str
    days: int
    kind: str          # "audit" or "run log"
    column: str
    keeps: str         # what is never deleted, in plain words
    delete: str        # one batch: $1 the age in days, $2 the batch size; returns the rows deleted


RULES: List[Rule] = [
    Rule("impact_cards", 400, "audit", "created_at",
         "the card each story shows now (its newest published or approved card) and every card waiting for review",
         "WITH old AS (SELECT c.id FROM impact_cards c WHERE c.created_at < now() - make_interval(days => $1) AND c.status <> 'review' "
         "AND NOT (c.status IN ('published', 'approved') AND c.id = (SELECT max(c2.id) FROM impact_cards c2 WHERE c2.story_id = c.story_id "
         "AND c2.status IN ('published', 'approved'))) ORDER BY c.id LIMIT $2) "
         "DELETE FROM impact_cards WHERE id IN (SELECT id FROM old)"),
    Rule("ai_cards", 400, "audit", "created_at",
         "the stored answer of each story's current version and of every wire item still held; only the world tasks' rows (story: and wire:)",
         "WITH old AS (SELECT x.story_id, x.version, x.task FROM ai_cards x WHERE x.created_at < now() - make_interval(days => $1) "
         "AND x.story_id ~ '^(story|wire):[0-9]{1,18}$' "
         "AND NOT EXISTS (SELECT 1 FROM news_stories s WHERE s.id = CASE WHEN x.story_id ~ '^story:[0-9]{1,18}$' THEN substr(x.story_id, 7)::bigint END "
         "AND s.version::text = x.version) "
         "AND NOT EXISTS (SELECT 1 FROM news_items i WHERE i.id = CASE WHEN x.story_id ~ '^wire:[0-9]{1,18}$' THEN substr(x.story_id, 6)::bigint END) "
         "LIMIT $2) DELETE FROM ai_cards a USING old WHERE a.story_id = old.story_id AND a.version = old.version AND a.task = old.task"),
    Rule("world_gold_runs", 400, "audit", "run_at", "the newest run",
         "WITH old AS (SELECT id FROM world_gold_runs WHERE run_at < now() - make_interval(days => $1) "
         "AND id <> (SELECT max(id) FROM world_gold_runs) ORDER BY id LIMIT $2) DELETE FROM world_gold_runs WHERE id IN (SELECT id FROM old)"),
    Rule("world_briefs", 400, "audit", "built_at", "the newest morning and evening edition",
         "WITH old AS (SELECT id FROM world_briefs WHERE built_at < now() - make_interval(days => $1) "
         "AND id NOT IN (SELECT max(id) FROM world_briefs GROUP BY edition) ORDER BY id LIMIT $2) "
         "DELETE FROM world_briefs WHERE id IN (SELECT id FROM old)"),
    Rule("world_classify_runs", 90, "run log", "run_at", "the newest run",
         "WITH old AS (SELECT id FROM world_classify_runs WHERE run_at < now() - make_interval(days => $1) "
         "AND id <> (SELECT max(id) FROM world_classify_runs) ORDER BY id LIMIT $2) DELETE FROM world_classify_runs WHERE id IN (SELECT id FROM old)"),
    Rule("ai_canary_runs", 90, "run log", "run_at", "each provider's newest run",
         "WITH old AS (SELECT id FROM ai_canary_runs WHERE run_at < now() - make_interval(days => $1) "
         "AND id NOT IN (SELECT max(id) FROM ai_canary_runs GROUP BY provider_id) ORDER BY id LIMIT $2) "
         "DELETE FROM ai_canary_runs WHERE id IN (SELECT id FROM old)"),
]
BY_TABLE = {r.table: r for r in RULES}


def describe() -> List[Dict[str, Any]]:
    """The retention as Console > World health shows it."""
    return [{"table": r.table, "days": r.days, "kind": r.kind, "keeps": r.keeps} for r in RULES]


def _count(tag: str) -> int:
    try:
        return int(str(tag).split()[-1])
    except (ValueError, IndexError):
        return 0


async def prune(pool: Any, now: Optional[datetime] = None, batch: int = BATCH, max_batches: int = MAX_BATCHES) -> Dict[str, Any]:
    """One night's housekeeping: each table's rows past its period deleted, the protected rows kept. Never raises for one table."""
    now = now or datetime.now(timezone.utc)
    t0 = time.monotonic()
    out: Dict[str, Any] = {"status": "ok", "at": now.isoformat(timespec="seconds"), "deleted": {}, "skipped": {}, "problems": []}
    for r in RULES:
        try:
            async with pool.acquire() as conn:
                if await conn.fetchval("SELECT to_regclass($1)", r.table) is None:
                    out["skipped"][r.table] = "no such table here (its part is not in yet)"
                    continue
                gone = 0
                for _ in range(max_batches):
                    async with conn.transaction():
                        await conn.execute("SET LOCAL statement_timeout = '30s'")
                        n = _count(await conn.execute(r.delete, r.days, batch))
                    gone += n
                    if n < batch:
                        break
                out["deleted"][r.table] = gone
        except Exception as e:   # one table's failure never stops the others, nor the job
            log.warning("world retention: %s could not be pruned", r.table, exc_info=True)
            out["problems"].append(f"{r.table}: {type(e).__name__}: {e}"[:200])
    out["seconds"] = round(time.monotonic() - t0, 2)
    if out["problems"]:
        out["status"] = "partial"
    try:
        async with pool.acquire() as conn:
            await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ($1, $2, now()) ON CONFLICT (key) DO UPDATE SET "
                               "value = EXCLUDED.value, updated_at = now()", META_KEY, jsonx.dumps(out).decode())
    except Exception:   # nosec B110 - the record of the last prune is a convenience for the Console
        pass
    return out


async def last(pool: Any) -> Optional[Dict[str, Any]]:
    try:
        async with pool.acquire() as conn:
            raw = await conn.fetchval("SELECT value FROM world_meta WHERE key = $1", META_KEY)
        return jsonx.loads(raw) if raw else None
    except Exception:
        return None
