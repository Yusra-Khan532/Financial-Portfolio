"""Task #655: the threshold table. defaults.py fills it once; after that the table is what the engine reads, so a value the team changes there stands."""

from __future__ import annotations

import logging
from typing import Dict, Iterable, Optional, Sequence, Tuple

from . import defaults

log = logging.getLogger("finlit.mfflags")

Key = Tuple[str, str, str, str]


class Thresholds:
    """{(flag, asset class, level, param): value}. get() takes the most specific asset class that has a row: the order the caller gives
    (sub-category key, then asset class, then "all")."""

    def __init__(self, rows: Iterable[Tuple[str, str, str, str, float]]):
        self.v: Dict[Key, float] = {(f, c, lv, p): float(x) for f, c, lv, p, x in rows}

    def get(self, flag: str, level: str, param: str, classes: Sequence[str] = ()) -> Optional[float]:
        for c in (*classes, "all"):
            x = self.v.get((flag, c, level, param))
            if x is not None:
                return x
        return None

    def has(self, flag: str, level: str, classes: Sequence[str] = ()) -> bool:
        """Whether the flag has any row at this level for one of these classes (a rule that has no row for a fund's class does not apply to it)."""
        cs = set((*classes, "all"))
        return any(k[0] == flag and k[2] == level and k[1] in cs for k in self.v)


def default_thresholds() -> Thresholds:
    return Thresholds((f, c, lv, p, x) for f, c, lv, p, x, _ in defaults.D)


async def sync_seed(pool) -> int:
    """On start: add the rulebook's starting values that the table does not have yet. A row that exists (as seeded or as the team changed it) is never
    touched. Returns the rows added. Never raises."""
    try:
        async with pool.acquire() as conn:
            before = await conn.fetchval("SELECT count(*) FROM mf_flag_thresholds")
            await conn.executemany(
                "INSERT INTO mf_flag_thresholds (flag_id, asset_class, level, param, value, note) VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING",
                [(f, c, lv, p, float(x), n or None) for f, c, lv, p, x, n in defaults.D])
            return int(await conn.fetchval("SELECT count(*) FROM mf_flag_thresholds")) - int(before)
    except Exception:
        log.warning("mf flag thresholds not seeded", exc_info=True)
        return 0


async def load(conn) -> Thresholds:
    rows = await conn.fetch("SELECT flag_id, asset_class, level, param, value FROM mf_flag_thresholds")
    if not rows:                                    # not seeded yet (a first start that failed to seed): the rulebook's own values
        return default_thresholds()
    return Thresholds((r["flag_id"], r["asset_class"], r["level"], r["param"], r["value"]) for r in rows)
